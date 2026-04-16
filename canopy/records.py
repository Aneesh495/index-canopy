"""Canonical serialization and atomic, no-clobber publication."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from .errors import AuditError
from .urls import digest

MAX_RECORD = 96_000_000


def encode(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True,
                      allow_nan=False).encode()


def fingerprint(value):
    return digest(encode(value))


def read(file):
    path = Path(file)
    if path.stat().st_size > MAX_RECORD:
        raise AuditError("record-limit")
    return json.loads(path.read_bytes(), parse_constant=reject_constant, object_pairs_hook=unique)


def reject_constant(_):
    raise AuditError("non-finite")


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise AuditError("duplicate-key")
    return obj


def publish(path, body):
    path = Path(path)
    if len(body) > MAX_RECORD:
        raise AuditError("record-limit")
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(body)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.link(tmp.name, path)
        except FileExistsError as exc:
            raise AuditError("output-exists") from exc
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def save(path, value):
    publish(path, encode(value) + b"\n")
