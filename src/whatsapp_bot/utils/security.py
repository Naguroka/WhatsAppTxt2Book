from __future__ import annotations

import base64
import hashlib
import hmac
from typing import Mapping


def compute_twilio_signature(url: str, params: Mapping[str, str], auth_token: str) -> str:
    signature_base = url
    for key in sorted(params):
        signature_base += key + params[key]
    digest = hmac.new(auth_token.encode("utf-8"), signature_base.encode("utf-8"), hashlib.sha1).digest()
    return base64.b64encode(digest).decode("utf-8")


def validate_twilio_signature(url: str, params: Mapping[str, str], signature: str, auth_token: str) -> bool:
    expected = compute_twilio_signature(url, params, auth_token)
    return hmac.compare_digest(expected, signature)


__all__ = ["compute_twilio_signature", "validate_twilio_signature"]
