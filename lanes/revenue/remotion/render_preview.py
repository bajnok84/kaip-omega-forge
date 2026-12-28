#!/usr/bin/env python3
"""Render a real 3-second 9:16 preview MP4 (90 frames @ 30fps) + keyframe PNG using Pillow + FFmpeg."""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont


REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
OUTPUT_DIR = pathlib.Path(
    os.environ.get(
        "OMEGA_REVENUE_OUTPUT_DIR",
        str(REPO_ROOT / "lanes" / "revenue" / "output" / "omega_pulse_3d"),
    )
)

KILL_SWITCH_CANDIDATES = [
    REPO_ROOT / "KILL_SWITCH.ON",
    REPO_ROOT / "lanes" / "revenue" / "KILL_SWITCH.ON",
    REPO_ROOT.parent / "KILL_SWITCH.ON",
    REPO_ROOT.parent.parent / "KILL_SWITCH.ON",
    REPO_ROOT.parent.parent / "00_core" / "KILL_SWITCH.ON",
    pathlib.Path("KILL_SWITCH.ON"),
]

WIDTH = 1080
HEIGHT = 1920
FPS = 30
DURATION_SEC = 3
TOTAL_FRAMES = FPS * DURATION_SEC


def check_kill_switch() -> None:
    """Halt immediately if KILL_SWITCH is active (P0-3)."""
    if os.environ.get("KILL_SWITCH", "").strip().upper() in {"1", "ON", "TRUE"}:
        print("HALT: KILL_SWITCH env var is active.", file=sys.stderr)
        sys.exit(2)
    for candidate in KILL_SWITCH_CANDIDATES:
        if candidate.exists():
            print(f"HALT: Kill switch active at {candidate}", file=sys.stderr)
            sys.exit(2)


def load_font(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    """Load DejaVuSans if present, otherwise fallback to Pillow default."""
    font_candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in font_candidates:
        if pathlib.Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def render_frame(frame_idx: int) -> Image.Image:
    """Draw a crisp 1080x1920 promo frame with EU AI Act Art. 50 watermark."""
    img = Image.new("RGB", (WIDTH, HEIGHT), color=(11, 16, 32))
    draw = ImageDraw.Draw(img)

    # Background accent bars
    draw.rectangle([48, 64, WIDTH - 48, 160], fill=(19, 27, 51), outline=(0, 229, 255), width=3)
    draw.rectangle([48, HEIGHT - 180, WIDTH - 48, HEIGHT - 64], fill=(19, 27, 51), outline=(124, 77, 255), width=3)

    # Animated neon pulse ring
    phase = (frame_idx % 30) / 30.0
    radius = int(210 + 45 * abs(0.5 - phase) * 2)
    cx, cy = WIDTH // 2, HEIGHT // 2 - 80
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], outline=(0, 229, 255), width=10)
    inner_r = int(radius * 0.72)
    draw.ellipse([cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r], outline=(124, 77, 255), width=6)

    font_lg = load_font(76)
    font_md = load_font(40)
    font_sm = load_font(28)

    # Top EU AI Act Art. 50 watermark
    draw.text((74, 96), "EU AI Act Art. 50: AI-Assisted Promotional Media", fill=(0, 229, 255), font=font_sm)

    # Center title & 0-P2W caption
    draw.text((150, cy + 280), "OMEGA PULSE 3D", fill=(238, 242, 255), font=font_lg)
    captions = [
        "HOOK: Pure 3D Skill. Zero Paywalls.",
        "PROOF: Godot 4.7.2 | MIT | 0-P2W",
        "CTA: Free Offline APK | MoR Ready",
    ]
    caption = captions[min(2, frame_idx // 30)]
    draw.text((150, cy + 390), caption, fill=(34, 197, 94), font=font_md)

    # Progress bar
    progress_w = int((WIDTH - 120) * ((frame_idx + 1) / TOTAL_FRAMES))
    draw.rectangle([60, HEIGHT - 230, 60 + progress_w, HEIGHT - 208], fill=(0, 229, 255))

    # Bottom bar
    draw.text((74, HEIGHT - 138), "Feher-Uzem v2.0 | 0 Ft Stack | STOP-2 Gate Active", fill=(166, 179, 208), font=font_sm)

    return img


def main() -> int:
    check_kill_switch()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    frame_png_path = OUTPUT_DIR / "preview_3s_frame.png"
    mp4_path = OUTPUT_DIR / "preview_3s_9x16.mp4"

    # Save representative keyframe (frame 45)
    keyframe = render_frame(45)
    keyframe.save(frame_png_path, format="PNG")

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin is None:
        print(f"PREVIEW_PNG_ONLY png={frame_png_path} (ffmpeg not found)")
        return 0

    with tempfile.TemporaryDirectory(prefix="omega_preview_") as tmp_dir:
        tmp_path = pathlib.Path(tmp_dir)
        for idx in range(TOTAL_FRAMES):
            frame_img = render_frame(idx)
            frame_img.save(tmp_path / f"frame_{idx:04d}.png", format="PNG")

        cmd = [
            ffmpeg_bin,
            "-y",
            "-framerate",
            str(FPS),
            "-i",
            str(tmp_path / "frame_%04d.png"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(mp4_path),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    print(f"PREVIEW_RENDER_OK png={frame_png_path} mp4={mp4_path} frames={TOTAL_FRAMES} fps={FPS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
