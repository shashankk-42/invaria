"""Isolated native Packet Tracer decoding and deterministic network examination."""

import hashlib
import json
import sys
from pathlib import Path

from .examiner import examine, verify_report
from .pka2xml import PkaError, decrypt_pka

DECODER_COMMIT = "efe407c41227d097f9469ed941f71371e7314074"
MAX_PKT_BYTES = 10_000_000


def analyze_file(path, filename=None):
    artifact = Path(path)
    size = artifact.stat().st_size
    if size < 32 or size > MAX_PKT_BYTES:
        raise ValueError("Packet Tracer upload must be between 32 bytes and 10 MB.")
    raw = artifact.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    try:
        xml_bytes = decrypt_pka(raw)
    except OSError as exc:
        raise ValueError("Packet Tracer decoder is unavailable. Build the pinned Twofish library and retry.") from exc
    except PkaError as exc:
        raise ValueError("The file could not be decoded as a supported Packet Tracer saved network.") from exc
    report = examine(xml_bytes, digest, filename or artifact.name, size, DECODER_COMMIT)
    if not verify_report(report, digest):
        raise ValueError("Network evidence did not match the extracted configuration snapshot.")
    return report


if __name__ == "__main__":
    if sys.platform != "win32":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
    try:
        print(json.dumps(analyze_file(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None), separators=(",", ":")))
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}))
        raise SystemExit(2)
