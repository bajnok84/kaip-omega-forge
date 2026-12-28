#!/usr/bin/env python3
"""
KaiP ZIK v4.0 Overlay-Lite Procedural 3D Avatar Bust Generator (.glb)
License: MIT
Zero PII, Zero network calls, 100% Python + NumPy + Pillow.
Generates a sleek, mobile-optimized binary glTF 2.0 avatar bust:
  - <= 4,500 triangles
  - <= 35 bones (11-bone rig)
  - Clean normals, UVs, embedded PNG texture, PBR material
  - Valid glTF 2.0 animations: idle_breath, listening_pulse
  - 4-byte chunk aligned
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import struct
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw


REPO_ROOT = Path(__file__).resolve().parents[3]
KILL_SWITCH_CANDIDATES = [
    REPO_ROOT / "KILL_SWITCH.ON",
    REPO_ROOT / "lanes" / "zik_body" / "KILL_SWITCH.ON",
    REPO_ROOT.parent / "KILL_SWITCH.ON",
    REPO_ROOT.parent.parent / "KILL_SWITCH.ON",
    Path("KILL_SWITCH.ON"),
]


def check_kill_switch(extra_path: str | None = None) -> None:
    """P0-3: Immediate halt if KILL_SWITCH.ON is present."""
    if os.environ.get("KILL_SWITCH", "").strip().upper() in {"1", "ON", "TRUE"}:
        print("KILL_SWITCH_ACTIVE: Halting immediately because env KILL_SWITCH is active.", file=sys.stderr)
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
            print(f"KILL_SWITCH_ACTIVE: Halting immediately because {p} exists.", file=sys.stderr)
            sys.exit(42)


def make_texture_png() -> bytes:
    """Generate a sleek 128x128 cyber-slate + cyan-accent PBR baseColor PNG."""
    img = Image.new("RGBA", (128, 128), (22, 28, 38, 255))
    draw = ImageDraw.Draw(img)
    # Top half: brushed dark titanium gradient
    for y in range(64):
        shade = 28 + int(18 * (y / 63.0))
        draw.line([(0, y), (127, y)], fill=(shade, shade + 6, shade + 14, 255))
    # Bottom half: cyan/teal visor & core accent band
    for y in range(64, 128):
        pulse = 180 + int(60 * math.sin((y - 64) / 63.0 * math.pi))
        draw.line([(0, y), (127, y)], fill=(20, pulse, 235, 255))
    # Subtle grid lines on visor region
    for x in range(0, 128, 16):
        draw.line([(x, 64), (x, 127)], fill=(10, 140, 180, 255), width=1)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


class MeshBuilder:
    """Accumulates indexed triangle meshes with positions, normals, UVs, joints, weights."""

    def __init__(self) -> None:
        self.positions: List[np.ndarray] = []
        self.normals: List[np.ndarray] = []
        self.uvs: List[np.ndarray] = []
        self.joints: List[np.ndarray] = []
        self.weights: List[np.ndarray] = []
        self.indices: List[np.ndarray] = []
        self.vert_count = 0

    def add_mesh(
        self,
        pos: np.ndarray,
        norm: np.ndarray,
        uv: np.ndarray,
        idx: np.ndarray,
        joint_index: int,
    ) -> None:
        n = pos.shape[0]
        j = np.zeros((n, 4), dtype=np.uint8)
        j[:, 0] = joint_index
        w = np.zeros((n, 4), dtype=np.float32)
        w[:, 0] = 1.0
        self.positions.append(pos.astype(np.float32))
        self.normals.append(norm.astype(np.float32))
        self.uvs.append(uv.astype(np.float32))
        self.joints.append(j)
        self.weights.append(w)
        self.indices.append((idx + self.vert_count).astype(np.uint16))
        self.vert_count += n

    def finalize(self) -> Dict[str, np.ndarray]:
        return {
            "POSITION": np.vstack(self.positions),
            "NORMAL": np.vstack(self.normals),
            "TEXCOORD_0": np.vstack(self.uvs),
            "JOINTS_0": np.vstack(self.joints),
            "WEIGHTS_0": np.vstack(self.weights),
            "INDICES": np.concatenate(self.indices),
        }


def make_uv_sphere(
    center: Tuple[float, float, float],
    radii: Tuple[float, float, float],
    rings: int,
    sectors: int,
    v_range: Tuple[float, float] = (0.05, 0.45),
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    cx, cy, cz = center
    rx, ry, rz = radii
    pos_list = []
    norm_list = []
    uv_list = []
    idx_list = []

    for r in range(rings + 1):
        phi = math.pi * r / rings
        y_unit = math.cos(phi)
        sin_phi = math.sin(phi)
        v = v_range[0] + (v_range[1] - v_range[0]) * (r / rings)
        for s in range(sectors + 1):
            theta = 2.0 * math.pi * s / sectors
            x_unit = sin_phi * math.cos(theta)
            z_unit = sin_phi * math.sin(theta)
            pos_list.append([cx + rx * x_unit, cy + ry * y_unit, cz + rz * z_unit])
            nx, ny, nz = x_unit / rx, y_unit / ry, z_unit / rz
            nlen = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            norm_list.append([nx / nlen, ny / nlen, nz / nlen])
            uv_list.append([s / sectors, v])

    stride = sectors + 1
    for r in range(rings):
        for s in range(sectors):
            a = r * stride + s
            b = a + stride
            if r != 0:
                idx_list.extend([a, b, a + 1])
            if r != rings - 1:
                idx_list.extend([a + 1, b, b + 1])

    return (
        np.array(pos_list, dtype=np.float32),
        np.array(norm_list, dtype=np.float32),
        np.array(uv_list, dtype=np.float32),
        np.array(idx_list, dtype=np.uint16),
    )


def make_tapered_cylinder(
    center: Tuple[float, float, float],
    r_bottom: float,
    r_top: float,
    height: float,
    sectors: int,
    z_scale: float = 1.0,
    v_range: Tuple[float, float] = (0.05, 0.45),
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    cx, cy, cz = center
    half_h = height * 0.5
    pos_list = []
    norm_list = []
    uv_list = []
    idx_list = []

    # Side rings (bottom and top)
    for ring_idx, (y_off, rad, v_val) in enumerate(
        [(-half_h, r_bottom, v_range[0]), (half_h, r_top, v_range[1])]
    ):
        for s in range(sectors + 1):
            theta = 2.0 * math.pi * s / sectors
            ct, st = math.cos(theta), math.sin(theta)
            pos_list.append([cx + rad * ct, cy + y_off, cz + rad * st * z_scale])
            slope = (r_bottom - r_top) / max(height, 1e-4)
            nx, ny, nz = ct, slope, st / max(z_scale, 1e-4)
            nlen = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            norm_list.append([nx / nlen, ny / nlen, nz / nlen])
            uv_list.append([s / sectors, v_val])

    stride = sectors + 1
    for s in range(sectors):
        a = s
        b = s + stride
        idx_list.extend([a, a + 1, b])
        idx_list.extend([a + 1, b + 1, b])

    # Bottom and top caps
    base_idx = len(pos_list)
    pos_list.append([cx, cy - half_h, cz])
    norm_list.append([0.0, -1.0, 0.0])
    uv_list.append([0.5, v_range[0]])
    for s in range(sectors + 1):
        theta = 2.0 * math.pi * s / sectors
        pos_list.append([cx + r_bottom * math.cos(theta), cy - half_h, cz + r_bottom * math.sin(theta) * z_scale])
        norm_list.append([0.0, -1.0, 0.0])
        uv_list.append([s / sectors, v_range[0]])
    for s in range(sectors):
        idx_list.extend([base_idx, base_idx + 1 + s + 1, base_idx + 1 + s])

    top_idx = len(pos_list)
    pos_list.append([cx, cy + half_h, cz])
    norm_list.append([0.0, 1.0, 0.0])
    uv_list.append([0.5, v_range[1]])
    for s in range(sectors + 1):
        theta = 2.0 * math.pi * s / sectors
        pos_list.append([cx + r_top * math.cos(theta), cy + half_h, cz + r_top * math.sin(theta) * z_scale])
        norm_list.append([0.0, 1.0, 0.0])
        uv_list.append([s / sectors, v_range[1]])
    for s in range(sectors):
        idx_list.extend([top_idx, top_idx + 1 + s, top_idx + 1 + s + 1])

    return (
        np.array(pos_list, dtype=np.float32),
        np.array(norm_list, dtype=np.float32),
        np.array(uv_list, dtype=np.float32),
        np.array(idx_list, dtype=np.uint16),
    )


def build_avatar_geometry() -> Dict[str, np.ndarray]:
    """
    Build sleek ZIK v4.0 Overlay-Lite bust bound to 11-bone rig:
      0: root
      1: spine
      2: chest
      3: neck
      4: head
      5: jaw
      6: visor
      7: antenna_l
      8: antenna_r
      9: shoulder_l
     10: shoulder_r
    """
    mb = MeshBuilder()

    # Chest / torso bust (joint 2)
    mb.add_mesh(*make_tapered_cylinder((0.0, 0.22, 0.0), 0.16, 0.21, 0.34, 18, z_scale=0.68, v_range=(0.05, 0.42)), 2)
    # Chest glowing core medallion (joint 2, cyan UV band)
    mb.add_mesh(*make_uv_sphere((0.0, 0.26, 0.13), (0.055, 0.055, 0.025), 8, 14, v_range=(0.60, 0.90)), 2)

    # Left & Right shoulder pauldrons (joints 9, 10)
    mb.add_mesh(*make_uv_sphere((-0.23, 0.34, 0.0), (0.09, 0.075, 0.085), 8, 14, v_range=(0.08, 0.40)), 9)
    mb.add_mesh(*make_uv_sphere((0.23, 0.34, 0.0), (0.09, 0.075, 0.085), 8, 14, v_range=(0.08, 0.40)), 10)

    # Neck (joint 3)
    mb.add_mesh(*make_tapered_cylinder((0.0, 0.44, 0.0), 0.075, 0.065, 0.12, 14, z_scale=0.90, v_range=(0.05, 0.35)), 3)

    # Head cranium (joint 4)
    mb.add_mesh(*make_uv_sphere((0.0, 0.62, 0.0), (0.145, 0.165, 0.155), 14, 22, v_range=(0.05, 0.45)), 4)

    # Jaw / chin plate (joint 5)
    mb.add_mesh(*make_uv_sphere((0.0, 0.52, 0.05), (0.105, 0.065, 0.11), 8, 16, v_range=(0.10, 0.42)), 5)

    # Visor band (joint 6, cyan emissive UV band)
    mb.add_mesh(*make_uv_sphere((0.0, 0.63, 0.095), (0.132, 0.042, 0.085), 8, 18, v_range=(0.58, 0.92)), 6)

    # Left & Right ear/comms antennas (joints 7, 8)
    mb.add_mesh(*make_tapered_cylinder((-0.155, 0.69, -0.01), 0.018, 0.008, 0.14, 10, z_scale=1.0, v_range=(0.58, 0.92)), 7)
    mb.add_mesh(*make_tapered_cylinder((0.155, 0.69, -0.01), 0.018, 0.008, 0.14, 10, z_scale=1.0, v_range=(0.58, 0.92)), 8)

    return mb.finalize()


def pad4(data: bytes, fill: bytes) -> bytes:
    rem = len(data) % 4
    if rem == 0:
        return data
    return data + fill * (4 - rem)


def generate_glb(output_path: Path) -> Dict[str, object]:
    geom = build_avatar_geometry()
    png_bytes = make_texture_png()

    # Build binary buffer
    bin_parts: List[bytes] = []
    buffer_views: List[Dict[str, object]] = []
    accessors: List[Dict[str, object]] = []

    def append_buffer(raw: bytes, target: int | None = None) -> int:
        # Align each bufferView to 4 bytes
        offset = sum(len(p) for p in bin_parts)
        pad = (-offset) % 4
        if pad:
            bin_parts.append(b"\x00" * pad)
            offset += pad
        bin_parts.append(raw)
        bv: Dict[str, object] = {
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(raw),
        }
        if target is not None:
            bv["target"] = target
        bv_idx = len(buffer_views)
        buffer_views.append(bv)
        return bv_idx

    def add_accessor(
        arr: np.ndarray,
        comp_type: int,
        acc_type: str,
        target: int | None = None,
        include_minmax: bool = False,
    ) -> int:
        bv_idx = append_buffer(arr.tobytes(), target=target)
        acc: Dict[str, object] = {
            "bufferView": bv_idx,
            "byteOffset": 0,
            "componentType": comp_type,
            "count": int(arr.shape[0]),
            "type": acc_type,
        }
        if include_minmax:
            if arr.ndim == 1:
                acc["min"] = [float(np.min(arr))]
                acc["max"] = [float(np.max(arr))]
            else:
                acc["min"] = [float(x) for x in np.min(arr, axis=0)]
                acc["max"] = [float(x) for x in np.max(arr, axis=0)]
        acc_idx = len(accessors)
        accessors.append(acc)
        return acc_idx

    # Mesh attribute accessors (GL_ARRAY_BUFFER = 34962, GL_ELEMENT_ARRAY_BUFFER = 34963)
    pos_acc = add_accessor(geom["POSITION"], 5126, "VEC3", target=34962, include_minmax=True)
    norm_acc = add_accessor(geom["NORMAL"], 5126, "VEC3", target=34962)
    uv_acc = add_accessor(geom["TEXCOORD_0"], 5126, "VEC2", target=34962)
    joints_acc = add_accessor(geom["JOINTS_0"], 5121, "VEC4", target=34962)
    weights_acc = add_accessor(geom["WEIGHTS_0"], 5126, "VEC4", target=34962)
    idx_acc = add_accessor(geom["INDICES"], 5123, "SCALAR", target=34963, include_minmax=True)

    # 11-bone skeleton inverseBindMatrices (identity 4x4 in column-major order)
    joint_names = [
        "root",
        "spine",
        "chest",
        "neck",
        "head",
        "jaw",
        "visor",
        "antenna_l",
        "antenna_r",
        "shoulder_l",
        "shoulder_r",
    ]
    num_joints = len(joint_names)
    ibm = np.repeat(np.eye(4, dtype=np.float32)[None, :, :], num_joints, axis=0)
    ibm_acc = add_accessor(ibm, 5126, "MAT4")

    # Embedded PNG texture bufferView
    png_bv_idx = append_buffer(png_bytes, target=None)

    # Animation 0: idle_breath (2.0s gentle chest/head breathing)
    t_idle = np.array([0.0, 1.0, 2.0], dtype=np.float32)
    t_idle_acc = add_accessor(t_idle, 5126, "SCALAR", include_minmax=True)
    chest_trans = np.array([[0.0, 0.0, 0.0], [0.0, 0.014, 0.0], [0.0, 0.0, 0.0]], dtype=np.float32)
    chest_trans_acc = add_accessor(chest_trans, 5126, "VEC3")
    head_rot_idle = np.array(
        [[0.0, 0.0, 0.0, 1.0], [0.018, 0.0, 0.0, 0.999838], [0.0, 0.0, 0.0, 1.0]],
        dtype=np.float32,
    )
    head_rot_idle_acc = add_accessor(head_rot_idle, 5126, "VEC4")

    # Animation 1: listening_pulse (1.0s alert head nod + visor/antenna pulse)
    t_listen = np.array([0.0, 0.5, 1.0], dtype=np.float32)
    t_listen_acc = add_accessor(t_listen, 5126, "SCALAR", include_minmax=True)
    visor_scale = np.array([[1.0, 1.0, 1.0], [1.04, 1.12, 1.04], [1.0, 1.0, 1.0]], dtype=np.float32)
    visor_scale_acc = add_accessor(visor_scale, 5126, "VEC3")
    ant_l_trans = np.array([[0.0, 0.0, 0.0], [0.0, 0.018, 0.0], [0.0, 0.0, 0.0]], dtype=np.float32)
    ant_l_trans_acc = add_accessor(ant_l_trans, 5126, "VEC3")

    bin_blob = pad4(b"".join(bin_parts), b"\x00")

    # Node layout:
    #  0: zik_avatar_root (mesh + skin)
    #  1..11: skeleton joints (root=1, spine=2, chest=3, neck=4, head=5, jaw=6, visor=7, antenna_l=8, antenna_r=9, shoulder_l=10, shoulder_r=11)
    nodes = [
        {"name": "zik_avatar_root", "children": [1], "mesh": 0, "skin": 0},
        {"name": "root", "children": [2], "translation": [0.0, 0.0, 0.0]},
        {"name": "spine", "children": [3], "translation": [0.0, 0.0, 0.0]},
        {"name": "chest", "children": [4, 10, 11], "translation": [0.0, 0.0, 0.0]},
        {"name": "neck", "children": [5], "translation": [0.0, 0.0, 0.0]},
        {"name": "head", "children": [6, 7, 8, 9], "translation": [0.0, 0.0, 0.0]},
        {"name": "jaw", "translation": [0.0, 0.0, 0.0]},
        {"name": "visor", "translation": [0.0, 0.0, 0.0]},
        {"name": "antenna_l", "translation": [0.0, 0.0, 0.0]},
        {"name": "antenna_r", "translation": [0.0, 0.0, 0.0]},
        {"name": "shoulder_l", "translation": [0.0, 0.0, 0.0]},
        {"name": "shoulder_r", "translation": [0.0, 0.0, 0.0]},
    ]

    gltf = {
        "asset": {
            "version": "2.0",
            "generator": "KaiP ZIK v4.0 Overlay-Lite Procedural Generator",
            "copyright": "MIT License - KAIP-OMEGA-FORGE",
            "extras": {
                "license": "MIT",
                "offline_only": True,
                "zero_pii": True,
            },
        },
        "scene": 0,
        "scenes": [{"name": "ZikOverlayScene", "nodes": [0]}],
        "nodes": nodes,
        "skins": [
            {
                "name": "ZikBustSkeleton",
                "inverseBindMatrices": ibm_acc,
                "joints": list(range(1, 1 + num_joints)),
                "skeleton": 1,
            }
        ],
        "meshes": [
            {
                "name": "ZikBustMesh",
                "primitives": [
                    {
                        "attributes": {
                            "POSITION": pos_acc,
                            "NORMAL": norm_acc,
                            "TEXCOORD_0": uv_acc,
                            "JOINTS_0": joints_acc,
                            "WEIGHTS_0": weights_acc,
                        },
                        "indices": idx_acc,
                        "material": 0,
                        "mode": 4,
                    }
                ],
            }
        ],
        "materials": [
            {
                "name": "ZikPbrCyberSlate",
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 0},
                    "metallicFactor": 0.45,
                    "roughnessFactor": 0.32,
                },
                "emissiveFactor": [0.02, 0.14, 0.20],
                "doubleSided": False,
            }
        ],
        "textures": [{"sampler": 0, "source": 0}],
        "samplers": [
            {
                "magFilter": 9729,
                "minFilter": 9987,
                "wrapS": 10497,
                "wrapT": 10497,
            }
        ],
        "images": [
            {
                "name": "zik_cyber_slate_tex",
                "bufferView": png_bv_idx,
                "mimeType": "image/png",
            }
        ],
        "animations": [
            {
                "name": "idle_breath",
                "samplers": [
                    {"input": t_idle_acc, "interpolation": "LINEAR", "output": chest_trans_acc},
                    {"input": t_idle_acc, "interpolation": "LINEAR", "output": head_rot_idle_acc},
                ],
                "channels": [
                    {"sampler": 0, "target": {"node": 3, "path": "translation"}},
                    {"sampler": 1, "target": {"node": 5, "path": "rotation"}},
                ],
            },
            {
                "name": "listening_pulse",
                "samplers": [
                    {"input": t_listen_acc, "interpolation": "LINEAR", "output": visor_scale_acc},
                    {"input": t_listen_acc, "interpolation": "LINEAR", "output": ant_l_trans_acc},
                    {"input": t_listen_acc, "interpolation": "LINEAR", "output": ant_l_trans_acc},
                ],
                "channels": [
                    {"sampler": 0, "target": {"node": 7, "path": "scale"}},
                    {"sampler": 1, "target": {"node": 8, "path": "translation"}},
                    {"sampler": 2, "target": {"node": 9, "path": "translation"}},
                ],
            },
        ],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }

    json_bytes = pad4(json.dumps(gltf, separators=(",", ":"), ensure_ascii=True).encode("utf-8"), b" ")
    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)

    glb_bytes = bytearray()
    glb_bytes.extend(struct.pack("<III", 0x46546C67, 2, total_len))  # 'glTF', version=2
    glb_bytes.extend(struct.pack("<II", len(json_bytes), 0x4E4F534A))  # 'JSON'
    glb_bytes.extend(json_bytes)
    glb_bytes.extend(struct.pack("<II", len(bin_blob), 0x004E4942))  # 'BIN\0'
    glb_bytes.extend(bin_blob)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(bytes(glb_bytes))

    tri_count = int(geom["INDICES"].shape[0] // 3)
    return {
        "glb_path": str(output_path),
        "triangles": tri_count,
        "bones": num_joints,
        "byte_size": len(glb_bytes),
        "animations": ["idle_breath", "listening_pulse"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="KaiP ZIK v4.0 Overlay-Lite GLB Generator")
    parser.add_argument(
        "--output",
        default=str(REPO_ROOT / "lanes" / "zik_body" / "assets" / "zik_v4_overlay_lite.glb"),
        help="Output .glb path",
    )
    parser.add_argument("--kill-switch-file", default=None, help="Optional KILL_SWITCH.ON path")
    args = parser.parse_args()

    check_kill_switch(args.kill_switch_file)
    stats = generate_glb(Path(args.output))
    print(json.dumps({"status": "GENERATED", **stats}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
