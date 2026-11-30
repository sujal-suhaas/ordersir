"""Private recording objects. A recording always reads through the backend it was saved to."""

import os
import tempfile
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.errors import ApiError


class RecordingStorage:
    def __init__(self):
        self.root = Path(os.getenv("ORDERSIR_AUDIO_DIR", "/data/audio"))
        self.remote = None
        self.available = False
        self.bucket = os.getenv("SUPABASE_STORAGE_BUCKET") or "recordings"
        options = {
            k: os.getenv("SUPABASE_S3_" + k, "").strip()
            for k in ("ENDPOINT", "REGION", "ACCESS_KEY_ID", "SECRET_ACCESS_KEY")
        }
        self.configured = all(options.values())
        if self.configured:
            try:
                self.remote = boto3.client(
                    "s3",
                    endpoint_url=options["ENDPOINT"],
                    region_name=options["REGION"],
                    aws_access_key_id=options["ACCESS_KEY_ID"],
                    aws_secret_access_key=options["SECRET_ACCESS_KEY"],
                    config=Config(
                        connect_timeout=3,
                        read_timeout=5,
                        retries={"total_max_attempts": 1},
                        s3={"addressing_style": "path"},
                    ),
                )
                self.remote.head_bucket(Bucket=self.bucket)
                self.available = True
            except (BotoCoreError, ClientError, ValueError):
                self.available = False

    def status(self):
        return {
            "active_backend": "supabase" if self.available else "local",
            "provider_status": "available"
            if self.available
            else ("unavailable" if self.configured else "key_missing"),
        }

    def save(self, key, data, mime):
        if self.remote:
            try:
                self.remote.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=mime)
                self.available = True
                return "supabase"
            except (BotoCoreError, ClientError):
                self.available = False
        target = self.root / key
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
            name = Path(temp.name)
            try:
                temp.write(data)
                temp.flush()
                os.fsync(temp.fileno())
            except BaseException:
                temp.close()
                name.unlink(missing_ok=True)
                raise
        try:
            os.replace(name, target)
        finally:
            name.unlink(missing_ok=True)
        return "local"

    def read(self, backend, key, start=0, end=None):
        try:
            if backend == "local":
                with (self.root / key).open("rb") as fh:
                    fh.seek(start)
                    return fh.read() if end is None else fh.read(end - start + 1)
            if self.remote:
                kwargs = {"Range": f"bytes={start}-{end}"} if end is not None else {}
                stream = self.remote.get_object(Bucket=self.bucket, Key=key, **kwargs)["Body"]
                try:
                    return stream.read()
                finally:
                    stream.close()
        except (OSError, BotoCoreError, ClientError):
            pass
        raise ApiError(503, "storage_unavailable", "Recording storage is temporarily unavailable.")

    def delete(self, backend, key):
        try:
            if backend == "local":
                (self.root / key).unlink(missing_ok=True)
                return
            if self.remote:
                self.remote.delete_object(Bucket=self.bucket, Key=key)
                return
        except (OSError, BotoCoreError, ClientError):
            pass
        raise ApiError(503, "storage_unavailable", "Recording storage is temporarily unavailable.")
