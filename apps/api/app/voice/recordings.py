"""Durable voice intake. Uploads, corrections and provider results always end in draft review."""

import asyncio
import hashlib
import re
from contextlib import suppress
from datetime import timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, File, Header, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, insert, select, text, update

from app.errors import ApiError
from app.identity.auth import Principal
from app.service.catalog import Identity, require_role
from app.service.order_tables import drafts
from app.service.orders import (
    available_items,
    lock_restaurant,
    menu,
    missing,
    now,
    persist_draft,
    session_row,
    utc,
)
from app.voice.providers import MAX_BYTES, Extractor, Speech, audio_type
from app.voice.storage import RecordingStorage
from app.voice.tables import audit, recordings, transcripts

router = APIRouter(prefix="/api/v1")
UPLOADS_PER_MINUTE = 20


class TranscriptChange(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=40000)
    expected_version: int = Field(ge=0)


def row_for(conn, user, rid):
    query = select(recordings).where(
        recordings.c.restaurant_id == user.restaurant_id, recordings.c.id == rid
    )
    if user.role == "waiter":
        query = query.where(recordings.c.waiter_id == user.id)
    row = conn.execute(query).mappings().first()
    if not row:
        raise missing()
    return row


def latest(conn, rid):
    return (
        conn.execute(
            select(transcripts)
            .where(transcripts.c.recording_id == rid)
            .order_by(transcripts.c.version.desc())
            .limit(1)
        )
        .mappings()
        .first()
    )


def view(conn, row):
    transcript = latest(conn, row.id)
    return {
        "id": row.id,
        "session_id": row.session_id,
        "created_at": utc(row.created_at),
        "status": row.status,
        "storage_backend": row.storage_backend,
        "transcript": {k: v for k, v in transcript.items() if k != "recording_id"}
        if transcript
        else None,
        "draft_id": row.draft_id,
        "failure_message": row.failure_message,
    }


def byte_range(value, size):
    if value is None:
        return 0, size - 1
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", value.strip(), re.IGNORECASE)
    if not match or not any(match.groups()) or any(len(part) > 20 for part in match.groups()):
        return None
    a, b = match.groups()
    if not a:
        return (max(0, size - int(b)), size - 1) if int(b) > 0 else None
    start, end = int(a), min(size - 1, int(b)) if b else size - 1
    return (start, end) if start <= end else None


def keyterms(conn, user, sid):
    # Session dishes first, followed by the restaurant's highest-selling active dishes.
    sales = conn.execute(
        text("""
        SELECT line->>'menu_item_id' AS item_id,
               bool_or(session_id = :sid) AS on_table,
               sum((line->>'quantity')::integer) AS units
        FROM orders CROSS JOIN LATERAL jsonb_array_elements(items) AS line
        WHERE restaurant_id = :tenant AND status <> 'cancelled'
        GROUP BY line->>'menu_item_id'
        ORDER BY on_table DESC, units DESC, item_id
    """),
        {"sid": sid, "tenant": user.restaurant_id},
    )
    names = {str(dish.id): dish.names["en"][:64] for dish in menu(conn, user) if dish.available}
    ordered = [names[row.item_id] for row in sales if row.item_id in names]
    return list(dict.fromkeys([*ordered, *sorted(names.values())]))[:50]


class Voice:
    def __init__(self, app):
        self.app = app
        self.engine = app.state.engine
        self.storage, self.speech, self.extractor = RecordingStorage(), Speech(), Extractor()
        self.wakeup = asyncio.Event()
        self.worker = None

    def status(self):
        def state(provider, remote, local):
            return {
                "active_backend": remote if provider.available else local,
                "provider_status": "available"
                if provider.available
                else ("unavailable" if provider.key else "key_missing"),
            }

        return {
            "speech": state(self.speech, "sarvam", "manual"),
            "extraction": state(self.extractor, "gemini", "rules"),
            "storage": self.storage.status(),
        }

    def start(self):
        with self.engine.begin() as conn:
            conn.execute(
                update(recordings)
                .where(recordings.c.status.in_(("uploaded", "processing")))
                .values(
                    status="uploaded" if self.speech.key else "awaiting_transcript", attempt=None
                )
            )
        self.worker = asyncio.create_task(self.run())
        self.wakeup.set()

    async def stop(self):
        self.worker.cancel()
        with suppress(asyncio.CancelledError):
            await self.worker

    async def run(self):
        while True:
            await self.wakeup.wait()
            self.wakeup.clear()
            while True:
                token = uuid4()
                with self.engine.begin() as conn:
                    row = (
                        conn.execute(
                            select(recordings)
                            .where(recordings.c.status == "uploaded")
                            .order_by(recordings.c.created_at)
                            .limit(1)
                            .with_for_update(skip_locked=True)
                        )
                        .mappings()
                        .first()
                    )
                    if row:
                        conn.execute(
                            update(recordings)
                            .where(recordings.c.id == row.id)
                            .values(status="processing", attempt=token)
                        )
                if row is None:
                    break
                try:
                    principal = Principal(
                        id=row.waiter_id,
                        restaurant_id=row.restaurant_id,
                        role="waiter",
                        name="Recording waiter",
                    )
                    with self.engine.connect() as conn:
                        terms = keyterms(conn, principal, row.session_id)
                        prior = latest(conn, row.id)
                    data = await asyncio.to_thread(
                        self.storage.read, row.storage_backend, row.object_key
                    )
                    result = await self.speech.transcribe(data, terms)
                    await self.apply(
                        principal, row.id, result, prior.version if prior else 0, token
                    )
                except Exception:  # noqa: BLE001 -- isolate a failed provider job from the next job
                    # Never persist vendor payloads, transcripts, tokens or exception text in a failure notice.
                    with self.engine.begin() as conn:
                        conn.execute(
                            update(recordings)
                            .where(recordings.c.id == row.id, recordings.c.attempt == token)
                            .values(
                                status="failed",
                                attempt=None,
                                failure_message="Transcription failed. Retry or type what was said.",
                            )
                        )

    async def apply(self, user, rid, result, expected, attempt=None):
        with self.engine.connect() as conn:
            row = row_for(conn, user, rid)
            if row.status == "deleted":
                raise missing()
            sid = row.session_id
        proposed = await self.app.state.drafts.extract(user, sid, result["text"])
        if any(segment["low_confidence"] for segment in result["segments"]):
            proposed["issues"].append(
                {
                    "id": str(uuid4()),
                    "code": "low_confidence",
                    "mention": result["text"],
                    "message": "Verify the unclear audio before confirming.",
                    "candidate_menu_item_ids": [],
                    "target_order_item_ids": [],
                }
            )
        with self.engine.begin() as conn:
            lock_restaurant(conn, user.restaurant_id)
            row = row_for(conn, user, rid)
            if row.status == "deleted":
                raise missing()
            current = latest(conn, row.id)
            if (current.version if current else 0) != expected or (
                attempt is not None and row.attempt != attempt
            ):
                raise ApiError(
                    409, "stale_transcript", "Reload the latest transcript.", view(conn, row)
                )
            session = session_row(conn, user, sid, write=True)
            if row.draft_id:
                prior_status = conn.scalar(
                    select(drafts.c.status).where(drafts.c.id == row.draft_id).with_for_update()
                )
                if prior_status == "confirmed":
                    raise ApiError(
                        409,
                        "draft_confirmed",
                        "Start a new recording for a change to a confirmed ticket.",
                        view(conn, row),
                    )
                conn.execute(
                    update(drafts)
                    .where(drafts.c.id == row.draft_id, drafts.c.status == "pending_review")
                    .values(status="discarded", revision=drafts.c.revision + 1)
                )
            available_items(conn, user, proposed["operations"])
            draft_id = persist_draft(
                conn,
                user,
                session,
                "voice",
                result["text"],
                proposed["operations"],
                proposed["issues"],
                row.id,
                proposed["expected_tickets"],
            )
            conn.execute(
                insert(transcripts).values(recording_id=row.id, version=expected + 1, **result)
            )
            conn.execute(
                update(recordings)
                .where(recordings.c.id == row.id)
                .values(status="transcribed", attempt=None, failure_message=None, draft_id=draft_id)
            )
            response = view(conn, row_for(conn, user, rid))
        await self.app.state.outbox_wakeup.publish()
        return response


@router.post("/sessions/{id}/recordings", status_code=202)
async def upload(
    id: UUID,
    request: Request,
    user: Identity,
    file: Annotated[UploadFile, File()],
    idempotency_key: Annotated[str, Header(min_length=1, max_length=200)],
):
    require_role(user, {"waiter"})
    voice = request.app.state.voice
    with voice.engine.connect() as conn:
        session_row(conn, user, id)
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ApiError(413, "audio_too_large", "Upload an audio file under 16 MiB.")
    kind = audio_type(data)
    if kind is None:
        raise ApiError(415, "unsupported_audio", "Upload a WAV, WebM, MP4, MP3 or Ogg audio file.")
    result = await asyncio.to_thread(save_upload, voice, user, id, data, kind, idempotency_key)
    if voice.speech.key:
        voice.wakeup.set()
    return result


def save_upload(voice, user, id, data, kind, idempotency_key):
    digest = hashlib.sha256(data).hexdigest()
    rid = uuid4()
    key = f"{user.restaurant_id}/{id}/{rid}.{kind[1]}"
    saved = None
    try:
        with voice.engine.begin() as conn:
            lock_restaurant(conn, user.restaurant_id)
            previous = (
                conn.execute(
                    select(recordings).where(
                        recordings.c.restaurant_id == user.restaurant_id,
                        recordings.c.waiter_id == user.id,
                        recordings.c.upload_key == idempotency_key,
                    )
                )
                .mappings()
                .first()
            )
            if previous:
                if previous.sha256 == digest and previous.session_id == id:
                    return view(conn, previous)
                raise ApiError(
                    409, "key_reused", "Use a new key for this upload.", view(conn, previous)
                )
            session_row(conn, user, id, write=True)
            count = conn.scalar(
                select(func.count())
                .select_from(recordings)
                .where(
                    recordings.c.restaurant_id == user.restaurant_id,
                    recordings.c.waiter_id == user.id,
                    recordings.c.created_at >= now() - timedelta(minutes=1),
                )
            )
            if count >= UPLOADS_PER_MINUTE:
                raise ApiError(429, "upload_limited", "Too many uploads. Try again in one minute.")
            saved = voice.storage.save(key, data, kind[0])
            conn.execute(
                insert(recordings).values(
                    id=rid,
                    restaurant_id=user.restaurant_id,
                    session_id=id,
                    waiter_id=user.id,
                    status="uploaded" if voice.speech.key else "awaiting_transcript",
                    storage_backend=saved,
                    object_key=key,
                    mime=kind[0],
                    sha256=digest,
                    size=len(data),
                    upload_key=idempotency_key,
                    created_at=now(),
                )
            )
            result = view(conn, row_for(conn, user, rid))
    except Exception:
        if saved:
            voice.storage.delete(saved, key)
        raise
    return result


@router.get("/recordings/{id}")
def detail(id: UUID, request: Request, user: Identity):
    require_role(user, {"waiter", "owner"})
    with request.app.state.engine.connect() as conn:
        return view(conn, row_for(conn, user, id))


@router.post("/recordings/{id}/transcript", status_code=202)
async def transcript(id: UUID, body: TranscriptChange, request: Request, user: Identity):
    require_role(user, {"waiter"})
    return await request.app.state.voice.apply(
        user,
        id,
        {"text": body.text, "source": "manual", "language": None, "segments": []},
        body.expected_version,
    )


@router.post("/recordings/{id}/reprocess", status_code=202)
async def reprocess(id: UUID, request: Request, user: Identity):
    require_role(user, {"waiter"})
    voice = request.app.state.voice
    with voice.engine.begin() as conn:
        lock_restaurant(conn, user.restaurant_id)
        row = row_for(conn, user, id)
        if row.status == "deleted":
            raise missing()
        session_row(conn, user, row.session_id, write=True)
        if (
            row.draft_id
            and conn.scalar(select(drafts.c.status).where(drafts.c.id == row.draft_id))
            == "confirmed"
        ):
            raise ApiError(
                409,
                "draft_confirmed",
                "Start a new recording for a change to a confirmed ticket.",
                view(conn, row),
            )
        if voice.speech.key and row.status not in {"uploaded", "processing"}:
            conn.execute(
                update(recordings)
                .where(recordings.c.id == id)
                .values(
                    status="uploaded",
                    failure_message=None,
                )
            )
        result = view(conn, row_for(conn, user, id))
    if voice.speech.key:
        voice.wakeup.set()
    return result


@router.get("/recordings/{id}/audio")
def audio(id: UUID, request: Request, user: Identity):
    require_role(user, {"waiter", "owner"})
    voice = request.app.state.voice
    with voice.engine.begin() as conn:
        row = row_for(conn, user, id)
        if row.status == "deleted":
            raise missing()
        bounds = byte_range(request.headers.get("range"), row.size)
        if bounds is None:
            return JSONResponse(
                status_code=416,
                content={
                    "code": "invalid_range",
                    "message": "Choose a byte range inside the recording.",
                    "field_errors": {},
                },
                headers={
                    "Content-Range": f"bytes */{row.size}",
                    "Cache-Control": "private, no-store",
                },
            )
        start, end = bounds
        data = voice.storage.read(row.storage_backend, row.object_key, start, end)
        conn.execute(
            insert(audit).values(recording_id=id, user_id=user.id, action="play", at=now())
        )
    headers = {
        "Cache-Control": "private, no-store",
        "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
    }
    if request.headers.get("range"):
        headers["Content-Range"] = f"bytes {start}-{end}/{row.size}"
        return Response(data, status_code=206, media_type=row.mime, headers=headers)
    return Response(data, media_type=row.mime, headers=headers)


@router.delete("/recordings/{id}", status_code=204)
def delete_recording(id: UUID, request: Request, user: Identity):
    require_role(user, {"owner"})
    voice = request.app.state.voice
    with voice.engine.begin() as conn:
        lock_restaurant(conn, user.restaurant_id)
        row = row_for(conn, user, id)
        if row.status != "deleted":
            voice.storage.delete(row.storage_backend, row.object_key)
            conn.execute(
                update(recordings)
                .where(recordings.c.id == id)
                .values(status="deleted", attempt=None, failure_message=None)
            )
            conn.execute(
                insert(audit).values(recording_id=id, user_id=user.id, action="delete", at=now())
            )
    return Response(status_code=204)
