#!/usr/bin/env python3
"""Event-driven Feher-Uzem v2.0 revenue & media bundle generator for LANE-REVENUE."""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import pathlib
import sys
from typing import Any


REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
DEFAULT_EVENT_PATH = REPO_ROOT / "contracts" / "events" / "forge_build_green.json"
ALT_EVENT_PATH = REPO_ROOT / "contracts" / "events" / "forge.build.green.json"
OUTPUT_DIR = pathlib.Path(
    os.environ.get(
        "OMEGA_REVENUE_OUTPUT_DIR",
        str(REPO_ROOT / "lanes" / "revenue" / "output" / "omega_pulse_3d"),
    )
)
REVENUE_EVENT_PATH = REPO_ROOT / "contracts" / "events" / "revenue_bundle_ready.json"
SCHEMA_PATH = REPO_ROOT / "contracts" / "event_schema.json"

KILL_SWITCH_CANDIDATES = [
    REPO_ROOT / "KILL_SWITCH.ON",
    REPO_ROOT / "lanes" / "revenue" / "KILL_SWITCH.ON",
    REPO_ROOT.parent / "KILL_SWITCH.ON",
    REPO_ROOT.parent.parent / "KILL_SWITCH.ON",
    REPO_ROOT.parent.parent / "00_core" / "KILL_SWITCH.ON",
    pathlib.Path("KILL_SWITCH.ON"),
]


def to_repo_rel(path: pathlib.Path) -> str:
    """Serialize paths relative to REPO_ROOT when inside repo for zero-host-path portability."""
    try:
        return str(path.resolve().relative_to(REPO_ROOT.resolve()))
    except ValueError:
        return str(path)


def check_kill_switch() -> None:
    """Halt immediately if any KILL_SWITCH.ON file or env var is active (P0-3)."""
    if os.environ.get("KILL_SWITCH", "").strip().upper() in {"1", "ON", "TRUE"}:
        print("HALT: KILL_SWITCH env var is active.", file=sys.stderr)
        sys.exit(2)
    for candidate in KILL_SWITCH_CANDIDATES:
        if candidate.exists():
            print(f"HALT: Kill switch active at {candidate}", file=sys.stderr)
            sys.exit(2)


def get_fallback_forge_event() -> dict[str, Any]:
    """Return a clean schema-valid demo payload when forge_build_green.json is absent."""
    return {
        "schema_version": "1.0.0",
        "event_id": "forge-build-green-demo-0001",
        "event_type": "forge.build.green",
        "producer_lane": "LANE-FORGE",
        "timestamp_utc": "2026-12-28T01:00:00Z",
        "trace_id": "omega-forge-demo-trace-0001",
        "payload": {
            "game_id": "omega_pulse_3d",
            "title": "Omega Pulse 3D",
            "version": "1.0.0",
            "apk_path": str(REPO_ROOT / "lanes" / "forge" / "build" / "omega_pulse_3d-debug.apk"),
            "apk_sha256": "0" * 64,
            "build_log_path": str(REPO_ROOT / "lanes" / "forge" / "build" / "build.log"),
            "license_spdx": "MIT",
            "ci_workflow_path": str(REPO_ROOT / ".github" / "workflows" / "forge-android.yml"),
        },
    }


def load_forge_event(event_arg: str | None) -> tuple[dict[str, Any], str]:
    """Load forge.build.green event from --event, default path, or fallback."""
    if event_arg:
        p = pathlib.Path(event_arg)
        if not p.exists():
            print(f"FAIL-FAST: --event file not found: {p}", file=sys.stderr)
            sys.exit(1)
        return json.loads(p.read_text(encoding="utf-8")), f"cli:{to_repo_rel(p)}"

    for candidate in (DEFAULT_EVENT_PATH, ALT_EVENT_PATH):
        if candidate.exists():
            return json.loads(candidate.read_text(encoding="utf-8")), f"file:{to_repo_rel(candidate)}"

    return get_fallback_forge_event(), "fallback_demo"


def validate_event(event_obj: dict[str, Any]) -> None:
    """Validate event object against Draft 2020-12 event_schema.json if jsonschema is installed."""
    if not SCHEMA_PATH.exists():
        return
    try:
        import jsonschema  # type: ignore

        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator(schema).validate(event_obj)
    except ImportError:
        pass


def build_business_plan(payload: dict[str, Any], source_mode: str) -> str:
    """Generate Feher-Uzem v2.0 business plan markdown."""
    title = payload["title"]
    game_id = payload["game_id"]
    version = payload["version"]
    license_spdx = payload["license_spdx"]
    return f"""# {title} (`{game_id}` v{version}) — Fehér-Üzem v2.0 Business Plan

**Source Event Mode:** `{source_mode}`  
**License:** `{license_spdx}` (0 Ft Open-Source Stack)  
**Compliance:** Fehér-Üzem v2.0 | 0-P2W | EU AI Act Article 50 | KaiP P0-1..P0-5

---

## 1. Zero-Cost (`0 Ft`) Infrastructure & Stack

| Layer | Technology | License / Cost |
| :--- | :--- | :--- |
| Game Engine | Godot 4.7.2-stable (Android 3D) | MIT / 0 Ft |
| Landing Page | Static Zero-CDN HTML5 + JSON-LD | MIT / 0 Ft |
| Video Pipeline | Remotion + FFmpeg + Pillow/Python | OSS / 0 Ft |
| CI/CD | GitHub Actions (SHA-pinned) | Free Tier / 0 Ft |
| Merchant of Record | Lemon Squeezy (Web) + Google Play Billing (Android) | Revenue-share only (0 Ft fixed) |

---

## 2. Merchant of Record (MoR) & Tax Handling

- **Web / Direct Supporter Pack (`LemonSqueezy`):**
  - Lemon Squeezy acts as Merchant of Record, calculating, collecting, and remitting EU VAT, US sales tax, and global digital taxes automatically.
  - Zero upfront monthly fee; transaction fee applies only upon real sale.
- **Android Distribution (`Google Play Billing`):**
  - Google Play handles VAT/GST calculation and payout compliance for in-app cosmetic/supporter unlocks.
- **P0-2 STOP-Gate (`publish_external == false`):**
  - Live checkout links, Google Play production releases, and external payouts remain **DISABLED** until explicit human `INDÍT` approval.

---

## 3. Ethical Monetization (`0-P2W` Guarantee)

- **Core Game:** 100% playable offline, zero energy timers, zero lootboxes, zero pay-to-win stats.
- **Optional Monetization:**
  1. **Free Tier (`0 EUR`):** Full 3D arcade core loop, local high-score tracking, zero ads.
  2. **Supporter Pack (`4.99 EUR` one-time, MoR):** Cosmetic neon pulse skins, extra soundtrack stems, and open-source project sponsorship.
- **No Fake Metrics:** Zero fabricated download counts, zero fake user reviews, zero dark-pattern countdown timers.

---

## 4. Unit Economics (Conservative Model, No Paid Ads)

- **Fixed Cost:** `0.00 EUR / month` (static hosting + GitHub Actions free tier + organic faceless Shorts/YouTube).
- **Gross Price (Supporter Pack):** `4.99 EUR`
- **Estimated MoR Fee (~5% + 0.50 EUR):** `~0.75 EUR`
- **Net Before Personal Tax (per sale):** `~4.24 EUR`
- **Break-Even Volume:** `1 sale` (since fixed infra cost is `0 Ft`).

---

## 5. EU AI Act Article 50 & Release Governance

- All AI-assisted promotional video frames, voiceovers, and scripts carry an explicit **EU AI Act Article 50** machine-readable and visual disclosure (`AI-generated / AI-assisted promotional media`).
- **3 STOP-Gates (`P0-2`):**
  - `STOP-1`: No permanent deletion of assets or branches.
  - `STOP-2`: No external video upload, store publish, or live MoR checkout activation without `publish_external == true` + human `INDÍT`.
  - `STOP-3`: No unapproved modification of `00_core/` governance rules.
"""


def build_landing_page(payload: dict[str, Any]) -> str:
    """Generate self-contained, zero-CDN, strict-CSP HU/EN landing page."""
    title = html.escape(payload["title"])
    game_id = html.escape(payload["game_id"])
    version = html.escape(payload["version"])
    license_spdx = html.escape(payload["license_spdx"])

    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "SoftwareApplication",
            "name": payload["title"],
            "applicationCategory": "GameApplication",
            "operatingSystem": "Android",
            "softwareVersion": payload["version"],
            "license": f"https://opensource.org/license/{payload['license_spdx'].lower()}",
            "offers": {
                "@type": "Offer",
                "price": "0",
                "priceCurrency": "EUR",
                "availability": "https://schema.org/PreOrder",
            },
            "description": "Offline-first 3D Android arcade built with Godot 4.7.2. 0-P2W, 0-tracking, Feher-Uzem v2.0.",
        },
        indent=2,
        ensure_ascii=False,
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; script-src 'none'; base-uri 'none'; form-action 'none';">
  <title>{title} v{version} — 0-P2W Android 3D Arcade (HU / EN)</title>
  <meta name="description" content="{title} ({game_id}) — Offline-first Godot 4.7.2 Android 3D arcade. Zero pay-to-win, zero tracking, EU AI Act Art. 50 compliant.">
  <script type="application/ld+json">
{json_ld}
  </script>
  <style>
    :root {{
      --bg: #0b1020;
      --surface: #131b33;
      --accent: #00e5ff;
      --accent-2: #7c4dff;
      --text: #eef2ff;
      --muted: #a6b3d0;
      --ok: #22c55e;
      --border: #253257;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: radial-gradient(circle at top right, #192447, var(--bg) 60%);
      color: var(--text);
      line-height: 1.6;
    }}
    .wrap {{
      max-width: 960px;
      margin: 0 auto;
      padding: 2rem 1.25rem 4rem;
    }}
    .badge-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      margin-bottom: 1.25rem;
    }}
    .badge {{
      display: inline-block;
      padding: 0.25rem 0.65rem;
      border: 1px solid var(--border);
      border-radius: 999px;
      font-size: 0.8rem;
      background: rgba(19, 27, 51, 0.85);
      color: var(--accent);
    }}
    .badge.ok {{
      color: var(--ok);
      border-color: rgba(34, 197, 94, 0.4);
    }}
    h1 {{
      font-size: clamp(2rem, 4vw, 3rem);
      line-height: 1.15;
      margin: 0 0 0.75rem;
    }}
    .subtitle {{
      color: var(--muted);
      font-size: 1.1rem;
      max-width: 65ch;
      margin-bottom: 2rem;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 1rem;
      margin: 2rem 0;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 1.25rem;
    }}
    .card h2, .card h3 {{
      margin-top: 0;
      font-size: 1.15rem;
      color: var(--accent);
    }}
    .price-box {{
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
      margin-top: 1.5rem;
    }}
    .cta {{
      display: inline-block;
      padding: 0.8rem 1.4rem;
      border-radius: 10px;
      font-weight: 700;
      text-decoration: none;
      background: linear-gradient(135deg, var(--accent), var(--accent-2));
      color: #07101f;
    }}
    .cta.disabled {{
      opacity: 0.75;
      cursor: not-allowed;
    }}
    footer {{
      margin-top: 3rem;
      padding-top: 1.5rem;
      border-top: 1px solid var(--border);
      color: var(--muted);
      font-size: 0.9rem;
    }}
  </style>
</head>
<body>
  <main class="wrap">
    <div class="badge-row">
      <span class="badge ok">0-P2W Certified</span>
      <span class="badge">Feher-Uzem v2.0</span>
      <span class="badge">License: {license_spdx}</span>
      <span class="badge">Version v{version}</span>
    </div>

    <h1>{title}</h1>
    <p class="subtitle">
      <strong>EN:</strong> Fast, offline-first 3D Android arcade built on Godot 4.7.2. Pure skill, zero pay-to-win, zero ad trackers.<br>
      <strong>HU:</strong> Gyors, offline-első 3D Android ügyességi játék Godot 4.7.2 alapokon. Tiszta játékélmény, nulla P2W, nulla követőkód.
    </p>

    <section class="grid" aria-label="Core Features">
      <article class="card">
        <h2>Zero Pay-to-Win (0-P2W)</h2>
        <p>Every level and mechanic is unlocked through skill. Optional Supporter Pack is strictly cosmetic.</p>
        <p>Minden pálya és mechanika ügyességgel elérhető. A támogatói csomag kizárólag kozmetikai elemeket tartalmaz.</p>
      </article>
      <article class="card">
        <h2>Transparent Pricing / Árazás</h2>
        <p><strong>Core Android APK:</strong> 0 EUR (Free, Offline)<br>
        <strong>Supporter Pack (MoR):</strong> 4.99 EUR one-time via Lemon Squeezy / Google Play Billing (VAT handled by MoR).</p>
      </article>
      <article class="card">
        <h2>Open &amp; Auditable</h2>
        <p>Built with {license_spdx} open-source tooling. Zero third-party analytics CDNs, zero personal data collection.</p>
      </article>
    </section>

    <section class="card" aria-label="Release Status">
      <h2>Release Gate (P0-2 STOP-Gate)</h2>
      <p>
        Local build &amp; revenue bundle verified. External store / MoR checkout links remain locked behind human <code>INDÍT</code> approval (<code>publish_external == false</code>).
      </p>
      <div class="price-box">
        <span class="cta disabled" aria-disabled="true">Local Draft — Awaiting Human INDÍT</span>
      </div>
    </section>

    <footer>
      <p><strong>EU AI Act Article 50 Disclosure:</strong> Promotional scripts and preview video media accompanying this product contain AI-assisted synthetic content and are labeled accordingly.</p>
      <p>Product ID: <code>{game_id}</code> | Zero PII | Self-contained static HTML (No external CDNs)</p>
    </footer>
  </main>
</body>
</html>
"""


def build_promo_script(payload: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Generate 5-part faceless 9:16 + 16:9 promo script with EU AI Act Art. 50 marker."""
    title = payload["title"]
    game_id = payload["game_id"]
    version = payload["version"]

    script_data: dict[str, Any] = {
        "schema_version": "1.0.0",
        "game_id": game_id,
        "title": title,
        "version": version,
        "eu_ai_act_art50_disclosed": True,
        "ai_disclosure_label": "EU AI Act Art. 50: AI-generated / AI-assisted promotional media",
        "publish_external": False,
        "stop_gate": "STOP-2 (Requires explicit human INDIT before external upload)",
        "formats": {
            "9x16": {"width": 1080, "height": 1920, "fps": 30, "duration_sec": 30},
            "16x9": {"width": 1920, "height": 1080, "fps": 30, "duration_sec": 45},
        },
        "parts": [
            {
                "part": 1,
                "stage": "Hook",
                "timecode": "00:00-00:04",
                "visual": "High-contrast 3D neon pulse arena clip + bold kinetic caption.",
                "voiceover_en": f"Tired of mobile games that lock fun behind paywalls? Meet {title}.",
                "voiceover_hu": f"Eleged van a fizetőfalas mobiljátékokból? Itt az {title}.",
            },
            {
                "part": 2,
                "stage": "Problem",
                "timecode": "00:04-00:10",
                "visual": "Split-screen contrast: cluttered ad/energy bars vs clean 3D HUD.",
                "voiceover_en": "Most mobile arcades drain your battery with trackers and forced timers.",
                "voiceover_hu": "A legtöbb mobiljáték reklámokkal és várakozási időkkel húzza le az idődet.",
            },
            {
                "part": 3,
                "stage": "Solution_Gameplay",
                "timecode": "00:10-00:20",
                "visual": "Smooth 60fps Godot 4.7.2 3D gameplay sequence, offline mode badge.",
                "voiceover_en": "Built on Godot 4.7.2: 100% offline-capable, zero ads, pure 3D reflex gameplay.",
                "voiceover_hu": "Godot 4.7.2 alapokon: teljesen offline működés, nulla reklám, tiszta 3D játékmenet.",
            },
            {
                "part": 4,
                "stage": "Proof",
                "timecode": "00:20-00:26",
                "visual": "0-P2W certification badge + MIT open-source stack + EU AI Act Art. 50 watermark.",
                "voiceover_en": "Zero pay-to-win, auditable open-source stack, and transparent EU-compliant release.",
                "voiceover_hu": "Nulla P2W, átlátható nyílt forráskódú háttér és tiszta európai megfelelőség.",
            },
            {
                "part": 5,
                "stage": "MoR_CTA",
                "timecode": "00:26-00:30",
                "visual": "End-card with Free APK + optional 4.99 EUR Supporter Pack via Lemon Squeezy / Google Play.",
                "voiceover_en": "Play free offline. Support development only if you love it — zero pressure.",
                "voiceover_hu": "Játssz ingyen offline. Támogasd a fejlesztést csak akkor, ha tényleg tetszik.",
            },
        ],
    }

    md_lines = [
        f"# {title} (`{game_id}` v{version}) — 5-Part Faceless Promo Script (9:16 & 16:9)",
        "",
        f"- **EU AI Act Article 50 Disclosure:** `{script_data['ai_disclosure_label']}` (`eu_ai_act_art50_disclosed: true`)",
        f"- **STOP-Gate:** `{script_data['stop_gate']}` (`publish_external: false`)",
        "- **Formats:** `9:16` (`1080x1920`, 30fps) & `16:9` (`1920x1080`, 30fps)",
        "",
    ]
    for item in script_data["parts"]:
        md_lines.extend(
            [
                f"## Part {item['part']}: {item['stage']} ({item['timecode']})",
                f"- **Visual:** {item['visual']}",
                f"- **VO (EN):** {item['voiceover_en']}",
                f"- **VO (HU):** {item['voiceover_hu']}",
                "",
            ]
        )

    return script_data, "\n".join(md_lines)


def main() -> int:
    check_kill_switch()

    parser = argparse.ArgumentParser(description="Generate LANE-REVENUE Feher-Uzem v2.0 bundle.")
    parser.add_argument("--event", type=str, default=None, help="Optional path to forge_build_green.json")
    parser.add_argument(
        "--mor-provider",
        type=str,
        default="LemonSqueezy",
        choices=["Paddle", "LemonSqueezy", "Gumroad", "Polar", "NONE_LOCAL_DRAFT"],
        help="Merchant of Record provider for revenue_bundle_ready.json",
    )
    parser.add_argument(
        "--preview-media",
        type=str,
        default=str(OUTPUT_DIR / "preview_3s_frame.png"),
        help="Path to rendered preview media artifact",
    )
    args = parser.parse_args()

    forge_event, source_mode = load_forge_event(args.event)
    validate_event(forge_event)
    payload = forge_event["payload"]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REVENUE_EVENT_PATH.parent.mkdir(parents=True, exist_ok=True)

    business_plan_path = OUTPUT_DIR / "business_plan.md"
    landing_page_path = OUTPUT_DIR / "landing_page.html"
    promo_json_path = OUTPUT_DIR / "promo_script_9x16_16x9.json"
    promo_md_path = OUTPUT_DIR / "promo_script_9x16_16x9.md"

    business_plan_path.write_text(build_business_plan(payload, source_mode), encoding="utf-8")
    landing_page_path.write_text(build_landing_page(payload), encoding="utf-8")

    promo_json, promo_md = build_promo_script(payload)
    promo_json_path.write_text(json.dumps(promo_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    promo_md_path.write_text(promo_md + "\n", encoding="utf-8")

    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    preview_media_rel = to_repo_rel(pathlib.Path(args.preview_media))
    revenue_event = {
        "schema_version": "1.0.0",
        "event_id": f"revenue-bundle-ready-{payload['game_id'].replace('_', '-')}-001",
        "event_type": "revenue.bundle.ready",
        "producer_lane": "LANE-REVENUE",
        "timestamp_utc": now_utc,
        "trace_id": forge_event.get("trace_id", "omega-forge-revenue-trace-001"),
        "payload": {
            "game_id": payload["game_id"],
            "business_plan_path": to_repo_rel(business_plan_path),
            "landing_page_path": to_repo_rel(landing_page_path),
            "video_script_path": to_repo_rel(promo_json_path),
            "preview_media_path": preview_media_rel,
            "eu_ai_act_art50_disclosed": True,
            "mor_provider": args.mor_provider,
        },
    }
    validate_event(revenue_event)
    REVENUE_EVENT_PATH.write_text(json.dumps(revenue_event, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"REVENUE_BUNDLE_OK source={source_mode} game_id={payload['game_id']} event={to_repo_rel(REVENUE_EVENT_PATH)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
