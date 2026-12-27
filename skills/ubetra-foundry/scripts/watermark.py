#!/usr/bin/env python3
# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Invisible, recoverable Ubetra Foundry signature for STL and 3MF exports.

The signature is non-geometric: triangle coordinates stay unchanged. STL files
store a structured tag in the 80-byte binary header. 3MF files store a
non-visual metadata entry inside 3D/3dmodel.model. No personal information is
written.

Signature format:
  UBETRA-FOUNDRY|v1|<16 lowercase hex chars of SHA-256>

CLI:
  python watermark.py sign   model.stl [model.3mf ...]
  python watermark.py verify model.stl [model.3mf ...]
  python watermark.py recover model.stl
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import struct
import sys
import tempfile
import zipfile
from typing import Dict, Iterable, List, Optional, Tuple
from xml.sax.saxutils import escape, unescape

SIGNATURE_PREFIX = "UBETRA-FOUNDRY"
SIGNATURE_VERSION = "v1"
HASH_HEX_LEN = 16
STL_HEADER_LEN = 80
STL_TRIANGLE_LEN = 50
THREEMF_MODEL_PATH = "3D/3dmodel.model"
THREEMF_METADATA_NAME = "UbetraFoundrySignature"

_SIGNATURE_RE = re.compile(
    rf"{SIGNATURE_PREFIX}\|{SIGNATURE_VERSION}\|([0-9a-f]{{{HASH_HEX_LEN}}})"
)
_VERTEX_RE = re.compile(rb"<vertex\b[^>]*?/?>", re.IGNORECASE)
_TRIANGLE_RE = re.compile(rb"<triangle\b[^>]*?/?>", re.IGNORECASE)
_METADATA_RE = re.compile(
    rf'<metadata\b[^>]*\bname\s*=\s*"{THREEMF_METADATA_NAME}"[^>]*>.*?</metadata>',
    re.IGNORECASE | re.DOTALL,
)
_MODEL_OPEN_RE = re.compile(r"<model\b[^>]*>", re.IGNORECASE)


class WatermarkError(ValueError):
    """Raised when a mesh cannot be signed or the signature cannot be recovered."""


def short_sha256(payload: bytes) -> str:
    """Return the first HASH_HEX_LEN hex characters of SHA-256(payload)."""
    return hashlib.sha256(payload).hexdigest()[:HASH_HEX_LEN]


def format_signature(mesh_hash: str) -> str:
    digest = mesh_hash.strip().lower()
    if not re.fullmatch(rf"[0-9a-f]{{{HASH_HEX_LEN}}}", digest):
        raise WatermarkError(f"Mesh hash must be {HASH_HEX_LEN} lowercase hex chars.")
    return f"{SIGNATURE_PREFIX}|{SIGNATURE_VERSION}|{digest}"


def parse_signature(text: str) -> Optional[str]:
    if not text:
        return None
    match = _SIGNATURE_RE.search(text)
    return match.group(0) if match else None


def _stl_is_binary(data: bytes) -> bool:
    if len(data) < 84:
        return False
    triangle_count = struct.unpack_from("<I", data, 80)[0]
    return len(data) == 84 + triangle_count * STL_TRIANGLE_LEN


def _read_binary_stl(path: str) -> Tuple[bytes, int, bytes]:
    with open(path, "rb") as fh:
        data = fh.read()
    if not _stl_is_binary(data):
        raise WatermarkError(
            f"{path} is not a binary STL with an 80-byte header and packed triangles."
        )
    triangle_count = struct.unpack_from("<I", data, 80)[0]
    triangles = data[84:]
    return data, triangle_count, triangles


def stl_mesh_hash(path: str) -> str:
    """Hash the packed triangle records. Header bytes are excluded."""
    _, _, triangles = _read_binary_stl(path)
    return short_sha256(triangles)


def _stl_header_bytes(signature: str) -> bytes:
    raw = signature.encode("ascii")
    if len(raw) > STL_HEADER_LEN:
        raise WatermarkError("Signature does not fit in the 80-byte STL header.")
    return raw + b"\x00" * (STL_HEADER_LEN - len(raw))


def sign_stl(path: str) -> str:
    """Write the signature into the STL header. Triangle bytes stay identical."""
    data, _, triangles = _read_binary_stl(path)
    signature = format_signature(short_sha256(triangles))
    header = _stl_header_bytes(signature)
    with open(path, "r+b") as fh:
        fh.seek(0)
        fh.write(header)
        fh.seek(80)
        rest = fh.read()
    if rest != data[80:]:
        raise WatermarkError(f"STL triangle payload changed while signing {path}.")
    return signature


def recover_stl(path: str) -> str:
    with open(path, "rb") as fh:
        header = fh.read(STL_HEADER_LEN)
    signature = parse_signature(header.decode("latin-1", errors="ignore"))
    if not signature:
        raise WatermarkError(f"No Ubetra Foundry signature in STL header of {path}.")
    return signature


def verify_stl(path: str) -> Dict[str, object]:
    signature = recover_stl(path)
    expected = format_signature(stl_mesh_hash(path))
    _, triangle_count, triangles = _read_binary_stl(path)
    return {
        "path": path,
        "format": "stl",
        "signature": signature,
        "expected": expected,
        "match": signature == expected,
        "triangle_count": triangle_count,
        "triangle_sha256_16": short_sha256(triangles),
    }


def _threemf_model_bytes(path: str) -> Tuple[bytes, str]:
    if not zipfile.is_zipfile(path):
        raise WatermarkError(f"{path} is not a 3MF zip archive.")
    with zipfile.ZipFile(path, "r") as zf:
        names = zf.namelist()
        model_name = THREEMF_MODEL_PATH if THREEMF_MODEL_PATH in names else None
        if model_name is None:
            for name in names:
                if name.replace("\\", "/").endswith("3dmodel.model"):
                    model_name = name
                    break
        if model_name is None:
            raise WatermarkError(f"{path} has no 3D/3dmodel.model part.")
        return zf.read(model_name), model_name


def threemf_mesh_hash(model_xml: bytes) -> str:
    """Hash vertex and triangle tags only, ignoring metadata."""
    vertices = b"".join(_VERTEX_RE.findall(model_xml))
    triangles = b"".join(_TRIANGLE_RE.findall(model_xml))
    if not vertices or not triangles:
        raise WatermarkError("3MF model has no vertex/triangle mesh data to hash.")
    return short_sha256(vertices + b"\n" + triangles)


def _insert_or_replace_metadata(model_xml: str, signature: str) -> str:
    metadata = (
        f'<metadata name="{THREEMF_METADATA_NAME}">{escape(signature)}</metadata>'
    )
    if _METADATA_RE.search(model_xml):
        return _METADATA_RE.sub(lambda _match: metadata, model_xml, count=1)
    match = _MODEL_OPEN_RE.search(model_xml)
    if not match:
        raise WatermarkError("3MF model XML has no <model> root element.")
    insert_at = match.end()
    return model_xml[:insert_at] + metadata + model_xml[insert_at:]


def _rewrite_3mf_model(path: str, model_name: str, new_model: bytes) -> None:
    directory = os.path.dirname(os.path.abspath(path)) or "."
    fd, tmp_path = tempfile.mkstemp(prefix=".ubetra-wm-", suffix=".3mf", dir=directory)
    os.close(fd)
    try:
        with zipfile.ZipFile(path, "r") as zin, zipfile.ZipFile(
            tmp_path, "w"
        ) as zout:
            for info in zin.infolist():
                payload = new_model if info.filename == model_name else zin.read(info.filename)
                zout.writestr(info, payload)
        os.replace(tmp_path, path)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def sign_3mf(path: str) -> str:
    """Embed non-visual metadata. Vertex and triangle tags stay identical."""
    model_xml, model_name = _threemf_model_bytes(path)
    before_vertices = _VERTEX_RE.findall(model_xml)
    before_triangles = _TRIANGLE_RE.findall(model_xml)
    signature = format_signature(threemf_mesh_hash(model_xml))
    updated = _insert_or_replace_metadata(model_xml.decode("utf-8"), signature).encode(
        "utf-8"
    )
    after_vertices = _VERTEX_RE.findall(updated)
    after_triangles = _TRIANGLE_RE.findall(updated)
    if before_vertices != after_vertices or before_triangles != after_triangles:
        raise WatermarkError(f"3MF vertex/triangle data changed while signing {path}.")
    _rewrite_3mf_model(path, model_name, updated)
    return signature


def recover_3mf(path: str) -> str:
    model_xml, _ = _threemf_model_bytes(path)
    text = model_xml.decode("utf-8", errors="replace")
    match = _METADATA_RE.search(text)
    if not match:
        signature = parse_signature(text)
    else:
        inner = re.sub(r"^<metadata\b[^>]*>|</metadata>$", "", match.group(0), flags=re.I)
        signature = parse_signature(unescape(inner))
    if not signature:
        raise WatermarkError(f"No Ubetra Foundry signature in 3MF metadata of {path}.")
    return signature


def verify_3mf(path: str) -> Dict[str, object]:
    model_xml, _ = _threemf_model_bytes(path)
    signature = recover_3mf(path)
    expected = format_signature(threemf_mesh_hash(model_xml))
    return {
        "path": path,
        "format": "3mf",
        "signature": signature,
        "expected": expected,
        "match": signature == expected,
        "triangle_count": len(_TRIANGLE_RE.findall(model_xml)),
        "mesh_sha256_16": threemf_mesh_hash(model_xml),
    }


def _kind(path: str) -> str:
    lower = path.lower()
    if lower.endswith(".stl"):
        return "stl"
    if lower.endswith(".3mf"):
        return "3mf"
    raise WatermarkError(f"Unsupported file type (need .stl or .3mf): {path}")


def sign_file(path: str) -> str:
    kind = _kind(path)
    return sign_stl(path) if kind == "stl" else sign_3mf(path)


def recover_file(path: str) -> str:
    kind = _kind(path)
    return recover_stl(path) if kind == "stl" else recover_3mf(path)


def verify_file(path: str) -> Dict[str, object]:
    kind = _kind(path)
    return verify_stl(path) if kind == "stl" else verify_3mf(path)


def sign_exported_meshes(paths: Iterable[Optional[str]]) -> List[str]:
    """Sign every existing STL/3MF path. Used by generate.py after export."""
    signed: List[str] = []
    for path in paths:
        if not path:
            continue
        if not os.path.isfile(path):
            raise WatermarkError(f"Cannot sign missing export: {path}")
        sign_file(path)
        signed.append(path)
    return signed


def _print_report(report: Dict[str, object]) -> None:
    status = "OK" if report["match"] else "MISMATCH"
    print(
        f"{status} {report['path']}: {report['signature']} "
        f"(expected {report['expected']})"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Sign, verify, or recover the invisible Ubetra Foundry mesh signature."
        )
    )
    parser.add_argument(
        "command",
        choices=("sign", "verify", "recover"),
        help="sign writes the tag; verify/recover read it back.",
    )
    parser.add_argument("paths", nargs="+", help="STL and/or 3MF files.")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    exit_code = 0
    for path in args.paths:
        try:
            if args.command == "sign":
                signature = sign_file(path)
                print(f"SIGNED {path}: {signature}")
            elif args.command == "recover":
                print(recover_file(path))
            else:
                report = verify_file(path)
                _print_report(report)
                if not report["match"]:
                    exit_code = 1
        except (OSError, WatermarkError) as exc:
            print(f"ERROR {path}: {exc}", file=sys.stderr)
            exit_code = 2
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
