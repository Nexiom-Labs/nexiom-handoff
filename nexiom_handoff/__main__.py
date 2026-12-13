"""Command-line entry point for local files."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from .protocol import HandoffError, validate


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise HandoffError("duplicate JSON key")
        obj[key] = value
    return obj


def _bad_number(_value):
    raise HandoffError("invalid JSON number")


def _load(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique,
                      parse_constant=_bad_number)
    if not isinstance(data, dict):
        raise HandoffError("expected a JSON object")
    return data


def _blob_id(path):
    # Hash exactly the bytes provided by the caller, including line endings.
    digest = hashlib.sha1(usedforsecurity=False)
    with path.open("rb") as stream:
        size = stream.seek(0, 2)
        stream.seek(0)
        digest.update(f"blob {size}\0".encode("ascii"))
        while chunk := stream.read(65536):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a Nexiom handoff offline.")
    parser.add_argument("request", type=Path)
    parser.add_argument("receipt", nargs="?", type=Path)
    parser.add_argument("--request-commit", help="expected Git commit ID from a trusted source")
    evidence = parser.add_mutually_exclusive_group()
    evidence.add_argument("--blob-sha", help="expected Git blob ID")
    evidence.add_argument("--blob-file", type=Path, help="compute Git blob ID from these bytes")
    parser.add_argument("--require-completed", action="store_true",
                        help="return 1 on a valid pending or blocked request")
    args = parser.parse_args(argv)
    try:
        request = _load(args.request)
        receipt = _load(args.receipt) if args.receipt is not None else None
        blob = _blob_id(args.blob_file) if args.blob_file is not None else args.blob_sha
        status = validate(request, receipt, request_commit=args.request_commit, blob_sha=blob)
    except (OSError, ValueError, RecursionError) as error:
        print(f"invalid: {error}", file=sys.stderr)
        return 2
    print(status)
    return int(args.require_completed and status != "completed")


if __name__ == "__main__":
    sys.exit(main())
