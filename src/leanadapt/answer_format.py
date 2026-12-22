"""Model-independent presentation normalization for LeanAdapt 1.0.1."""

import re

FORMAT_POLICY = "single-backtick-v1"


def unwrap(body, finish):
    """Remove one complete inline wrapper before the existing proof checks."""
    if (
        finish != "stop"
        or not isinstance(body, str)
        or len(body.encode("utf-8")) > 32768
    ):
        return body
    match = re.fullmatch(r"`([^`]+)`", body.strip())
    return match[1] if match else body
