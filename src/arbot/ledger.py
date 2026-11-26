"""Append-only, hash-chained (and optionally HMAC-signed) decision ledger.

Each entry commits to the previous entry's hash, the exact request bytes (digest), the policy pack
and board config digests, the risk result, and the approving roles. Edit or delete any historical
line and `arbot ledger verify` fails. Ship the head hash to your SIEM / WORM store for non-repudiation.
"""
from __future__ import annotations
import hashlib, hmac, json, os
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def _canon(d: dict) -> bytes:
    return json.dumps(d, sort_keys=True, separators=(",", ":")).encode()


def _entries(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def file_digest(p: str) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def append(path: str | Path, record: dict, key: str | None = None, now: str | None = None) -> dict:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    es = _entries(path)
    body = dict(record)
    body["seq"] = len(es) + 1
    body["ts"] = now or datetime.now(timezone.utc).isoformat(timespec="seconds")
    body["prev"] = es[-1]["hash"] if es else GENESIS
    body["hash"] = hashlib.sha256(_canon(body)).hexdigest()
    key = key if key is not None else os.environ.get("ARB_LEDGER_KEY")
    if key:
        body["sig"] = hmac.new(key.encode(), body["hash"].encode(), hashlib.sha256).hexdigest()
    with path.open("a") as fh:
        fh.write(json.dumps(body, sort_keys=True) + "\n")
    return body


def verify(path: str | Path, key: str | None = None) -> tuple[bool, str]:
    es = _entries(Path(path))
    key = key if key is not None else os.environ.get("ARB_LEDGER_KEY")
    prev = GENESIS
    for i, e in enumerate(es, 1):
        e2 = dict(e)
        h, sig = e2.pop("hash"), e2.pop("sig", None)
        if e["seq"] != i:
            return False, f"entry {i}: sequence gap/reorder (seq={e['seq']})"
        if e["prev"] != prev:
            return False, f"entry {i}: broken chain (prev hash mismatch)"
        if hashlib.sha256(_canon(e2)).hexdigest() != h:
            return False, f"entry {i}: content altered (hash mismatch)"
        if key:
            if not sig or not hmac.compare_digest(sig, hmac.new(key.encode(), h.encode(), hashlib.sha256).hexdigest()):
                return False, f"entry {i}: signature invalid or missing"
        prev = h
    return True, f"OK: {len(es)} entries, head={prev[:16]}…" if es else "OK: empty ledger"
