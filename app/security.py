"""
HMAC-signed decision tokens for the Accept/Reject email links, so the
webhook needs no login/auth system for the demo.
"""

import hashlib
import hmac
import json
import os
import time

SECRET = os.environ.get("WEBHOOK_SIGNING_SECRET", "dev-secret-change-me").encode()
TOKEN_TTL_SECONDS = 60 * 60 * 24 * 7  # a week -- developer may not act immediately


def make_decision_token(thread_id: str, decision: str) -> str:
    payload = {"thread_id": thread_id, "decision": decision, "ts": int(time.time())}
    body = json.dumps(payload, separators=(",", ":")).encode()
    sig = hmac.new(SECRET, body, hashlib.sha256).hexdigest()
    return f"{body.hex()}.{sig}"


def verify_decision_token(token: str) -> dict:
    body_hex, sig = token.split(".", 1)
    body = bytes.fromhex(body_hex)
    expected_sig = hmac.new(SECRET, body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        raise ValueError("invalid signature")

    payload = json.loads(body)
    if time.time() - payload["ts"] > TOKEN_TTL_SECONDS:
        raise ValueError("token expired")

    return payload
