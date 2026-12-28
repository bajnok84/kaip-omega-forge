#!/usr/bin/env python3
"""
KaiP ZIK v4.0 Overlay-Lite GLB Binary QA Verifier
Validates glTF 2.0 binary chunks, budgets (<=4500 tris, <=35 bones, <=5MB),
normals, UVs, PBR material, animations (idle_breath, listening_pulse),
MIT license, 0-PII, and KILL_SWITCH.ON guard. Writes lanes/zik_body/qa_report.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List


MAX_TRIANGLES = 4500
MAX_BONES = 35
MAX_BYTES = 5 * 1024 * 1024
REQUIRED_ANIMATIONS = {"idle_breath", "listening_pulse"}

PII_PATTERN = re.compile(
    r"(BEGIN (RSA|OPENSSH|EC|PGP) PRIVATE KEY|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}|[A-Za-z0-9._%+-]+@(gmail|yahoo|outlook|hotmail)\.)"
)

REPO_ROOT = Path(__file__).resolve().parents[3]
KILL_SWITCH_CANDIDATES = [
    REPO_ROOT / "KILL_SWITCH.ON",
    REPO_ROOT / "lanes" / "zik_body" / "KILL_SWITCH.ON",
    REPO_ROOT.parent / "KILL_SWITCH.ON",
    REPO_ROOT.parent.parent / "KILL_SWITCH.ON",
    Path("KILL_SWITCH.ON"),
]


def check_kill_switch(extra_path: str | None = None) -> None:
    if os.environ.get("KILL_SWITCH", "").strip().upper() in {"1", "ON", "TRUE"}:
        print("KILL_SWITCH_ACTIVE: Halting QA verifier because env KILL_SWITCH is active.", file=sys.stderr)
        sys.exit(42)
    candidates = list(KILL_SWITCH_CANDIDATES)
    if extra_path:
        candidates.insert(0, Path(extra_path))
    for env_key in ("KAIP_KILL_SWITCH_PATH", "KILL_SWITCH_FILE"):
        env_ks = os.environ.get(env_key)
        if env_ks:
            candidates.insert(0, Path(env_ks))
    for p in candidates:
        if p.exists():
            print(f"KILL_SWITCH_ACTIVE: Halting QA verifier because {p} exists.", file=sys.stderr)
            sys.exit(42)


def verify_glb(glb_path: Path, report_path: Path) -> Dict[str, Any]:
    errors: List[str] = []
    if not glb_path.exists():
        raise FileNotFoundError(f"Missing GLB file: {glb_path}")

    raw = glb_path.read_bytes()
    byte_size = len(raw)
    sha256 = hashlib.sha256(raw).hexdigest()

    if byte_size < 20:
        errors.append("GLB smaller than 20-byte header + chunk minimum")
    if byte_size > MAX_BYTES:
        errors.append(f"GLB exceeds 5 MB budget: {byte_size} > {MAX_BYTES}")

    magic, version, declared_length = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67:
        errors.append(f"Invalid GLB magic: 0x{magic:08x} != 0x46546c67")
    if version != 2:
        errors.append(f"Unsupported glTF version: {version} != 2")
    if declared_length != byte_size:
        errors.append(f"Declared length {declared_length} != actual byte size {byte_size}")

    offset = 12
    chunks: List[Dict[str, Any]] = []
    json_doc: Dict[str, Any] = {}
    bin_chunk_len = 0

    while offset < byte_size:
        if offset + 8 > byte_size:
            errors.append(f"Truncated chunk header at offset {offset}")
            break
        chunk_len, chunk_type = struct.unpack_from("<II", raw, offset)
        offset += 8
        if chunk_len % 4 != 0:
            errors.append(f"Chunk at offset {offset - 8} is not 4-byte aligned (len={chunk_len})")
        if offset + chunk_len > byte_size:
            errors.append(f"Chunk overruns file end at offset {offset}")
            break
        chunk_data = raw[offset : offset + chunk_len]
        chunks.append({"type": f"0x{chunk_type:08x}", "length": chunk_len})
        if chunk_type == 0x4E4F534A:  # JSON
            json_text = chunk_data.decode("utf-8").rstrip(" \x00")
            if PII_PATTERN.search(json_text):
                errors.append("P0-1 PII/secret pattern detected in glTF JSON chunk")
            json_doc = json.loads(json_text)
        elif chunk_type == 0x004E4942:  # BIN\0
            bin_chunk_len = chunk_len
        offset += chunk_len

    if not json_doc:
        errors.append("Missing JSON chunk in GLB")
    if bin_chunk_len == 0:
        errors.append("Missing or empty BIN chunk in GLB")

    asset = json_doc.get("asset", {})
    if asset.get("version") != "2.0":
        errors.append(f"glTF asset.version must be '2.0', got {asset.get('version')}")

    license_spdx = asset.get("extras", {}).get("license")
    if license_spdx != "MIT":
        errors.append(f"Expected commercial MIT license in asset.extras.license, got {license_spdx}")

    # Triangle budget
    accessors = json_doc.get("accessors", [])
    triangles = 0
    has_normals = False
    has_uvs = False
    for mesh in json_doc.get("meshes", []):
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            if "NORMAL" in attrs:
                has_normals = True
            if "TEXCOORD_0" in attrs:
                has_uvs = True
            idx_acc_id = prim.get("indices")
            if idx_acc_id is not None and 0 <= idx_acc_id < len(accessors):
                triangles += int(accessors[idx_acc_id].get("count", 0)) // 3

    if not (0 < triangles <= MAX_TRIANGLES):
        errors.append(f"Triangle budget violation: {triangles} (allowed 1..{MAX_TRIANGLES})")
    if not has_normals:
        errors.append("Missing NORMAL vertex attribute")
    if not has_uvs:
        errors.append("Missing TEXCOORD_0 vertex attribute")

    # Bone budget
    skins = json_doc.get("skins", [])
    bones = len(skins[0].get("joints", [])) if skins else 0
    if not (0 < bones <= MAX_BONES):
        errors.append(f"Bone budget violation: {bones} (allowed 1..{MAX_BONES})")

    # PBR Material check
    materials = json_doc.get("materials", [])
    has_pbr = any("pbrMetallicRoughness" in m for m in materials)
    if not has_pbr:
        errors.append("Missing PBR metallicRoughness material")

    # Animations check
    anim_names = [a.get("name", "") for a in json_doc.get("animations", [])]
    missing_anims = sorted(REQUIRED_ANIMATIONS - set(anim_names))
    if missing_anims:
        errors.append(f"Missing required animations: {missing_anims}")

    for anim in json_doc.get("animations", []):
        if not anim.get("samplers") or not anim.get("channels"):
            errors.append(f"Animation '{anim.get('name')}' has empty samplers or channels")

    passed = len(errors) == 0
    try:
        glb_path_str = str(glb_path.resolve().relative_to(REPO_ROOT.resolve()))
    except ValueError:
        glb_path_str = str(glb_path)
    report = {
        "schema_version": "1.0.0",
        "pass": passed,
        "glb_path": glb_path_str,
        "sha256": sha256,
        "gltf_version": asset.get("version"),
        "magic": "glTF",
        "byte_size": byte_size,
        "max_bytes": MAX_BYTES,
        "triangles": triangles,
        "max_triangles": MAX_TRIANGLES,
        "bones": bones,
        "max_bones": MAX_BONES,
        "has_normals": has_normals,
        "has_uvs": has_uvs,
        "has_pbr_material": has_pbr,
        "animations": anim_names,
        "chunks": chunks,
        "license_spdx": license_spdx or "UNKNOWN",
        "zero_pii": not any("PII" in e for e in errors),
        "kill_switch_checked": True,
        "errors": errors,
    }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="KaiP ZIK v4.0 Overlay-Lite GLB QA Verifier")
    parser.add_argument(
        "--glb",
        default=str(REPO_ROOT / "lanes" / "zik_body" / "assets" / "zik_v4_overlay_lite.glb"),
        help="Input .glb path",
    )
    parser.add_argument(
        "--report",
        default=str(REPO_ROOT / "lanes" / "zik_body" / "qa_report.json"),
        help="Output qa_report.json path",
    )
    parser.add_argument("--kill-switch-file", default=None, help="Optional KILL_SWITCH.ON path")
    args = parser.parse_args()

    check_kill_switch(args.kill_switch_file)
    report = verify_glb(Path(args.glb), Path(args.report))
    print(json.dumps(report, indent=2))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
