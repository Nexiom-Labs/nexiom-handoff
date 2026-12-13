"""Validate decoded JSON messages without resolving paths or calling services."""

import re
from typing import Literal


class HandoffError(ValueError):
    """A handoff violates the protocol or disagrees with supplied evidence."""


def _object(value, label):
    if not isinstance(value, dict):
        raise HandoffError(f"{label} must be an object")
    return value


def _text(record, key, label):
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise HandoffError(f"{label}.{key} must be a nonempty string")
    return value


def _check_sha(value, expected, label):
    if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{40}", value):
        raise HandoffError(f"{label} must be a full lowercase SHA-1 object ID")
    if value == "0" * 40:
        raise HandoffError(f"{label} cannot be the null Git ID")
    if expected is not None and value != expected:
        raise HandoffError(f"{label} does not match supplied evidence")


def validate(
    request: dict,
    receipt: dict | None = None,
    *,
    request_commit: str | None = None,
    blob_sha: str | None = None,
) -> Literal["pending", "completed", "blocked"]:
    """Return the message state or raise HandoffError. Supply trusted IDs separately."""
    _object(request, "request")
    if request.get("version") != "0.1":
        raise HandoffError("request.version must be 0.1")
    for field in ("id", "from", "to", "repository", "branch", "operation"):
        value = _text(request, field, "request")
        if value != value.strip() or not value.isprintable():
            raise HandoffError(f"request.{field} contains padding or control characters")
    if request["id"] in (".", "..") or any(c in request["id"] for c in "/\\:"):
        raise HandoffError("request.id must be a single filename component")
    payload = _object(request.get("input"), "request.input")
    reading = request["operation"] == "read_repository"
    if reading:
        for field in ("path", "challenge"):
            _text(payload, field, "request.input")

    if receipt is None:
        if request_commit is not None or blob_sha is not None:
            raise HandoffError("evidence checks require a receipt")
        return "pending"

    _object(receipt, "receipt")
    for key, source in (("version", "version"), ("id", "id"), ("from", "to"), ("to", "from")):
        if receipt.get(key) != request[source]:
            raise HandoffError(f"receipt.{key} must match request.{source}")
    _check_sha(receipt.get("request_commit"), request_commit, "receipt.request_commit")

    if receipt.get("status") == "blocked":
        _text(receipt, "blocker", "receipt")
        if "result" in receipt or blob_sha is not None:
            raise HandoffError("a blocked receipt cannot carry a result or verify a blob")
        return "blocked"
    if receipt.get("status") != "completed":
        raise HandoffError("receipt.status must be completed or blocked")
    if "blocker" in receipt:
        raise HandoffError("a completed receipt cannot include a blocker")
    result = _object(receipt.get("result"), "receipt.result")
    if not result:
        raise HandoffError("receipt.result must contain evidence")
    if reading:
        for field in ("path", "challenge"):
            if result.get(field) != payload[field]:
                raise HandoffError(f"receipt.result.{field} differs from request.input.{field}")
        _check_sha(result.get("blob_sha"), blob_sha, "receipt.result.blob_sha")
    elif blob_sha is not None:
        raise HandoffError("blob verification requires read_repository")
    return "completed"
