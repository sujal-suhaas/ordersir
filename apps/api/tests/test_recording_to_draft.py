"""OS-09 gate. Only generated silence and simulated provider responses are used here."""

import asyncio
import io
import json
import re
import time
import wave
from uuid import uuid4

import httpx
import pytest
from botocore.exceptions import EndpointConnectionError
from sqlalchemy import select, update
from test_demo_access import API, bearer, checked, demo, start
from test_first_ticket import create_session

from app.db import restaurants, users
from app.identity.auth import hash_secret
from app.service.draft_contract import MenuCandidate
from app.voice.providers import Extractor, Speech, chunks
from app.voice.tables import audit, recordings, transcripts


def wav_file(frames):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", ""))
        wav.writeframes(frames)
    return buf.getvalue()


def silence(seconds=1):
    return wav_file(bytes(seconds * 32000))


def upload(client, who, sid, data, key="clip-one"):
    return client.post(
        f"{API}/sessions/{sid}/recordings",
        headers={**who, "Idempotency-Key": key},
        files={"file": ("customer.wav", data, "audio/wav")},
    )


def wait_result(client, who, url, state):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        row = checked(client.get(url, headers=who), "Recording")
        if row["status"] == state:
            return row
        time.sleep(0.03)
    raise AssertionError(row)


def test_private_recording_to_reviewable_draft(database, monkeypatch, tmp_path):
    monkeypatch.setenv("ORDERSIR_AUDIO_DIR", str(tmp_path))
    clip = silence()
    with start(database) as client:
        waiter = bearer(demo(client, "waiter"))
        owner = bearer(demo(client, "admin"))
        kitchen = bearer(demo(client, "kitchen"))
        sid = create_session(client, waiter)["id"]
        first = checked(upload(client, waiter, sid, clip), "Recording", 202)
        url = f"{API}/recordings/{first['id']}"
        assert (first["status"], first["storage_backend"]) == ("awaiting_transcript", "local")
        assert checked(upload(client, waiter, sid, clip), "Recording", 202) == first
        checked(upload(client, waiter, sid, silence(2)), "ConflictError", 409)
        assert upload(client, waiter, sid, b"not audio", "bad-clip").status_code == 415
        whole = client.get(url + "/audio", headers=waiter)
        assert whole.status_code == 200 and whole.content == clip
        assert whole.headers["cache-control"] == "private, no-store"
        for value, expected in (
            ("bytes=2-5", clip[2:6]),
            ("bytes=-7", clip[-7:]),
            ("bytes=9-", clip[9:]),
        ):
            part = client.get(url + "/audio", headers={**owner, "Range": value})
            assert part.status_code == 206 and part.content == expected
        assert (
            client.get(url + "/audio", headers={**waiter, "Range": "bytes=99999999-"}).status_code
            == 416
        )
        assert client.get(url + "/audio", headers=kitchen).status_code == 403
        assert client.get(url + "/audio").status_code == 401
        with database.begin() as conn:
            tenant, uid = uuid4(), uuid4()
            conn.execute(restaurants.insert().values(id=tenant, name="Other"))
            conn.execute(
                users.insert().values(
                    id=uid,
                    restaurant_id=tenant,
                    role="owner",
                    name="Other owner",
                    identifier="other",
                    credential_hash=hash_secret("test-only-other"),
                )
            )
        outsider = bearer(
            checked(
                client.post(
                    API + "/auth/login", json={"identifier": "other", "password": "test-only-other"}
                ),
                "AuthSession",
            )
        )
        assert client.get(url, headers=outsider).status_code == 404
        assert client.get(url + "/audio", headers=outsider).status_code == 404
        assert client.delete(url, headers=outsider).status_code == 404
        draft1 = checked(
            client.post(
                url + "/transcript",
                headers=waiter,
                json={"text": "one coffee", "expected_version": 0},
            ),
            "Recording",
            202,
        )
        draft2 = checked(
            client.post(
                url + "/transcript",
                headers=waiter,
                json={
                    "text": "two chicken lollipops and one chicken biryani",
                    "expected_version": 1,
                },
            ),
            "Recording",
            202,
        )
        assert draft2["transcript"]["version"] == 2
        assert client.get(url, headers=waiter).json()["draft_id"] == draft2["draft_id"]
        checked(
            client.post(
                API + "/drafts/" + draft1["draft_id"] + "/confirm",
                headers={**waiter, "Idempotency-Key": "stale-voice"},
                json={"revision": 1, "acknowledge_preparing_change": False},
            ),
            "ConflictError",
            409,
        )
        assert (
            checked(client.get(API + "/drafts/" + draft1["draft_id"], headers=waiter), "Draft")[
                "status"
            ]
            == "discarded"
        )
        draft = checked(client.get(API + "/drafts/" + draft2["draft_id"], headers=waiter), "Draft")
        assert draft["source"] == "voice" and draft["recording_id"] == first["id"]
        assert [op["quantity"] for op in draft["operations"]] == [2, 1]
        assert client.get(API + "/kitchen/orders", headers=kitchen).json()["tickets"] == []
        checked(
            client.post(
                url + "/transcript", headers=waiter, json={"text": "old", "expected_version": 0}
            ),
            "ConflictError",
            409,
        )
        assert client.delete(url, headers=waiter).status_code == 403
        assert client.delete(url, headers=owner).status_code == 204
        assert client.get(url + "/audio", headers=owner).status_code == 404
        assert not list(tmp_path.rglob("*.wav"))
        with database.connect() as conn:
            assert conn.execute(select(audit.c.action).order_by(audit.c.id)).scalars().all() == [
                "play"
            ] * 4 + ["delete"]
            assert conn.execute(
                select(transcripts.c.version).order_by(transcripts.c.version)
            ).scalars().all() == [1, 2]


def test_provider_failure_keeps_audio_and_recovers(database, monkeypatch, tmp_path):
    monkeypatch.setenv("ORDERSIR_AUDIO_DIR", str(tmp_path))
    monkeypatch.setenv("SARVAM_API_KEY", "simulated")

    class Unavailable:
        def head_bucket(self, **_):
            raise EndpointConnectionError(endpoint_url="simulated")

        def put_object(self, **_):
            raise EndpointConnectionError(endpoint_url="simulated")

    for k in ("ENDPOINT", "REGION", "ACCESS_KEY_ID", "SECRET_ACCESS_KEY"):
        monkeypatch.setenv("SUPABASE_S3_" + k, "simulated")
    monkeypatch.setattr("app.voice.storage.boto3.client", lambda *a, **k: Unavailable())

    async def unavailable(*_):
        raise TimeoutError("simulated")

    monkeypatch.setattr("app.voice.providers.Speech.transcribe", unavailable)
    with start(database) as client:
        who = bearer(demo(client, "waiter"))
        sid = create_session(client, who)["id"]
        row = checked(upload(client, who, sid, silence()), "Recording", 202)
        url = f"{API}/recordings/{row['id']}"
        assert row["storage_backend"] == "local"
        assert wait_result(client, who, url, "failed")["failure_message"]
        assert client.get(url + "/audio", headers=who).content == silence()
        assert client.get(API + "/config").json()["storage"] == {
            "active_backend": "local",
            "provider_status": "unavailable",
        }

        async def working(*_):
            return {
                "source": "sarvam",
                "language": "en-IN",
                "text": "one coffee",
                "segments": [
                    {"start_ms": 0, "end_ms": 800, "text": "one coffee", "low_confidence": True}
                ],
            }

        monkeypatch.setattr("app.voice.providers.Speech.transcribe", working)
        checked(client.post(url + "/reprocess", headers=who), "Recording", 202)
        result = wait_result(client, who, url, "transcribed")
        assert result["transcript"]["source"] == "sarvam"
        assert (
            client.get(API + "/drafts/" + result["draft_id"], headers=who).json()["issues"][0][
                "code"
            ]
            == "low_confidence"
        )


def test_normalization_splits_before_provider_limit():
    parts = list(chunks(silence(27)))
    assert [p[:2] for p in parts] == [(0, 25000), (25000, 2000)]
    for _, _, data in parts:
        with wave.open(io.BytesIO(data), "rb") as wav:
            assert (wav.getnchannels(), wav.getframerate(), wav.getsampwidth()) == (1, 16000, 2)


def test_normalization_prefers_a_pause():
    tone = (8000).to_bytes(2, "little") * 16000
    clip = wav_file(tone * 20 + bytes(32000) + tone * 8)
    parts = list(chunks(clip))
    assert [p[:2] for p in parts] == [(0, 21000), (21000, 8000)]


def mock_transport(monkeypatch, handler):
    original = httpx.AsyncClient
    monkeypatch.setattr(
        "app.voice.providers.httpx.AsyncClient",
        lambda **opts: original(transport=httpx.MockTransport(handler), **opts),
    )


@pytest.mark.parametrize("failure", ["limit", "bad_target", "valid"])
def test_gemini_transport_checks_scope_and_retries_once(monkeypatch, failure):
    monkeypatch.setenv("GEMINI_API_KEY", "simulated")
    item = MenuCandidate(
        id=uuid4(), names={"en": "Coffee"}, aliases=(), category="Drinks", available=True
    )
    calls = []

    async def respond(request):
        calls.append(request)
        assert request.headers["x-goog-api-key"] == "simulated"
        body = json.loads(request.content)
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        context = json.loads(body["contents"][0]["parts"][0]["text"])
        assert context["menu"][0]["id"] == str(item.id)
        assert context["recent_turns"] == ["previous turn"]
        if failure == "limit":
            return httpx.Response(429)
        proposal = {
            "operations": [
                {
                    "type": "add_item",
                    "menu_item_id": str(item.id if failure == "valid" else uuid4()),
                    "instructions": "serve warm",
                    "quantity": 2,
                }
            ],
            "issues": [],
        }
        return httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(proposal)}]}}]}
        )

    mock_transport(monkeypatch, respond)
    extractor = Extractor()
    result = asyncio.run(
        extractor.extract(
            "one coffee", menu=(item,), lines=(), recent_confirmed_turns=("previous turn",)
        )
    )
    assert result.operations[0].menu_item_id == item.id
    assert (len(calls), result.operations[0].quantity, extractor.available) == (
        (1, 2, True) if failure == "valid" else (2, 1, False)
    )


def test_sarvam_parallel_parts_preserve_timestamp_order(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "simulated")
    monkeypatch.setattr(
        "app.voice.providers.chunks",
        lambda _: [(i * 25000, 25000, f"generated-part-{i}".encode()) for i in range(5)],
    )
    active = peak = 0
    attempts = []

    async def respond(request):
        nonlocal active, peak
        assert request.headers["api-subscription-key"] == "simulated"
        body = await request.aread()
        assert b"saaras:v4" in body and b'["Coffee"]' in body
        index = int(re.search(rb"generated-part-(\d+)", body)[1])
        attempts.append(index)
        active += 1
        peak = max(peak, active)
        await asyncio.sleep((5 - index) * 0.002)
        active -= 1
        if index == 2 and attempts.count(2) == 1:
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "transcript": str(index),
                "language_code": "en-IN",
                "segments": [{"start": 0.2, "end": 0.7, "text": str(index), "confidence": 0.5}],
            },
        )

    mock_transport(monkeypatch, respond)
    result = asyncio.run(Speech().transcribe(b"generated", ["Coffee"]))
    assert (peak, attempts.count(2), result["text"]) == (3, 2, "0 1 2 3 4")
    assert [seg["start_ms"] for seg in result["segments"]] == [i * 25000 + 200 for i in range(5)]
    assert all(seg["low_confidence"] for seg in result["segments"])


def test_supabase_private_range_and_delete(database, monkeypatch, tmp_path):
    for key in ("ENDPOINT", "REGION", "ACCESS_KEY_ID", "SECRET_ACCESS_KEY"):
        monkeypatch.setenv("SUPABASE_S3_" + key, "simulated")
    monkeypatch.setenv("ORDERSIR_AUDIO_DIR", str(tmp_path))
    objects = {}

    class Bucket:
        def head_bucket(self, **_):
            pass

        def put_object(self, Bucket, Key, Body, ContentType):
            assert ContentType == "audio/wav"
            objects[(Bucket, Key)] = Body

        def get_object(self, Bucket, Key, Range):
            start, end = map(int, Range.removeprefix("bytes=").split("-"))
            return {"Body": io.BytesIO(objects[(Bucket, Key)][start : end + 1])}

        def delete_object(self, Bucket, Key):
            del objects[(Bucket, Key)]

    monkeypatch.setattr("app.voice.storage.boto3.client", lambda *a, **k: Bucket())
    with start(database) as client:
        who = bearer(demo(client, "waiter"))
        owner = bearer(demo(client, "admin"))
        sid = create_session(client, who)["id"]
        row = checked(upload(client, who, sid, silence()), "Recording", 202)
        assert row["storage_backend"] == "supabase" and len(objects) == 1
        url = f"{API}/recordings/{row['id']}"
        response = client.get(url + "/audio", headers={**who, "Range": "bytes=3-5"})
        assert (response.status_code, response.content) == (206, silence()[3:6])
        assert client.delete(url, headers=owner).status_code == 204
        assert not objects and not list(tmp_path.rglob("*.wav"))


def test_upload_limits_allow_replaying_a_successful_upload(database, monkeypatch, tmp_path):
    monkeypatch.setenv("ORDERSIR_AUDIO_DIR", str(tmp_path))
    monkeypatch.setattr("app.voice.recordings.UPLOADS_PER_MINUTE", 1)
    clip = silence()
    with start(database) as client:
        who = bearer(demo(client, "waiter"))
        sid = create_session(client, who)["id"]
        row = checked(upload(client, who, sid, clip), "Recording", 202)
        assert checked(upload(client, who, sid, clip), "Recording", 202)["id"] == row["id"]
        assert upload(client, who, sid, clip, "another").status_code == 429
        monkeypatch.setattr("app.voice.recordings.MAX_BYTES", 16)
        assert upload(client, who, sid, clip, "large").status_code == 413


def test_restart_without_speech_key_recovers_an_interrupted_recording(
    database, monkeypatch, tmp_path
):
    monkeypatch.setenv("ORDERSIR_AUDIO_DIR", str(tmp_path))
    with start(database) as client:
        who = bearer(demo(client, "waiter"))
        sid = create_session(client, who)["id"]
        row = checked(upload(client, who, sid, silence()), "Recording", 202)
        url = f"{API}/recordings/{row['id']}"
    with database.begin() as conn:
        conn.execute(
            update(recordings)
            .where(recordings.c.id == row["id"])
            .values(status="processing", attempt=uuid4())
        )
    with start(database) as client:
        who = bearer(demo(client, "waiter"))
        assert checked(client.get(url, headers=who), "Recording")["status"] == "awaiting_transcript"
        assert client.get(url + "/audio", headers=who).content == silence()
