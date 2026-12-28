"""0 Ft Multi-Source Daily Radar Collector with KILL_SWITCH.ON, 8.0s timeout, and 429 failover."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .asi06_sanitizer import SanitizationError, SanitizedRadarRecord, sanitize_record
from .sandbox_pr_guard import build_radar_pr_event, emit_radar_pr_event

DEFAULT_TIMEOUT_SEC = 8.0
REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_KILL_SWITCH_PATHS = (
    REPO_ROOT / "KILL_SWITCH.ON",
    REPO_ROOT.parent / "KILL_SWITCH.ON",
    REPO_ROOT.parent.parent / "KILL_SWITCH.ON",
    Path("KILL_SWITCH.ON"),
)
DEFAULT_SCHEMA_PATH = REPO_ROOT / "contracts" / "event_schema.json"
DEFAULT_EVENT_OUT = REPO_ROOT / "contracts" / "events" / "radar_pr_proposed.json"
DEFAULT_DIGEST_OUT = REPO_ROOT / "lanes" / "radar" / "radar_digest.json"


class KillSwitchError(RuntimeError):
    """Raised immediately when KILL_SWITCH.ON is active (P0-3)."""


class CollectorNetworkError(RuntimeError):
    """Raised on HTTP timeout, 402 paid-API rejection, or exhausted failover."""


@dataclass(frozen=True)
class ProviderEndpoint:
    name: str
    url: str
    headers: dict[str, str]


def check_kill_switch(extra_paths: tuple[Path, ...] = ()) -> None:
    """Halt immediately if KILL_SWITCH=ON env or KILL_SWITCH.ON file exists."""
    if os.environ.get("KILL_SWITCH", "").strip().upper() == "ON":
        raise KillSwitchError("KILL_SWITCH_ENV_ACTIVE")
    for path in DEFAULT_KILL_SWITCH_PATHS + extra_paths:
        if path.exists():
            raise KillSwitchError(f"KILL_SWITCH_FILE_ACTIVE:{path}")


def build_gateway_config_from_env() -> dict[str, str]:
    """Read optional Cloudflare AI Gateway failover config from environment only."""
    return {
        "cf_gateway_url": os.environ.get("CF_AI_GATEWAY_URL", "").strip(),
        "cf_gateway_token": os.environ.get("CF_AI_GATEWAY_TOKEN", "").strip(),
        "github_token": os.environ.get("GITHUB_TOKEN", "").strip(),
    }


def fetch_with_failover(
    endpoints: list[ProviderEndpoint],
    timeout_sec: float = DEFAULT_TIMEOUT_SEC,
) -> tuple[str, str]:
    """Fetch using 100% of primary quota; failover only on HTTP 429 or transport error."""
    if timeout_sec <= 0 or timeout_sec > 10.0:
        raise ValueError("TIMEOUT_OUT_OF_GUARD_RANGE")

    last_err = "NO_ENDPOINTS"
    for ep in endpoints:
        check_kill_switch()
        req = urllib.request.Request(ep.url, headers=ep.headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                status = getattr(resp, "status", 200)
                if status == 402:
                    raise CollectorNetworkError(f"PAID_API_BLOCKED_402:{ep.name}")
                body = resp.read().decode("utf-8", errors="replace")
                return ep.name, body
        except urllib.error.HTTPError as exc:
            if exc.code == 402:
                raise CollectorNetworkError(f"PAID_API_BLOCKED_402:{ep.name}") from exc
            if exc.code == 429:
                last_err = f"HTTP_429_QUOTA_EXHAUSTED:{ep.name}"
                continue
            last_err = f"HTTP_{exc.code}:{ep.name}"
            continue
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = f"DISCONNECTED:{ep.name}:{exc}"
            continue

    raise CollectorNetworkError(last_err)


def get_deterministic_dry_run_items() -> list[dict[str, str]]:
    """Return local sanitized-ready 0 Ft OSS radar candidates for deterministic dry-run."""
    return [
        {
            "title": "microsoft/TRELLIS.2",
            "source_url": "https://github.com/microsoft/TRELLIS",
            "license_spdx": "MIT",
            "raw_text": (
                "TRELLIS 2 provides MIT-licensed structured 3D asset generation with native glTF export. "
                "Supports offline procedural mesh workflows compatible with Godot 4.7.2 mobile renderers. "
                "Zero runtime API fees and commercial-safe MIT licensing verified."
            ),
        }
    ]


def collect_live_github_items(query: str = "godot+android+3d+license:mit") -> tuple[str, list[dict[str, Any]]]:
    """Query read-only GitHub REST API (with optional Jina/CF Gateway failover) under 8.0s timeout."""
    check_kill_switch()
    env_cfg = build_gateway_config_from_env()
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "KAIP-OMEGA-FORGE-RADAR/1.0",
    }
    if env_cfg["github_token"]:
        headers["Authorization"] = f"Bearer {env_cfg['github_token']}"

    encoded_q = urllib.parse.quote(query, safe="+:")
    gh_url = f"https://api.github.com/search/repositories?q={encoded_q}&sort=stars&order=desc&per_page=3"
    endpoints = [ProviderEndpoint(name="github_rest_api", url=gh_url, headers=headers)]

    if env_cfg["cf_gateway_url"]:
        gw_headers = {"User-Agent": "KAIP-OMEGA-FORGE-RADAR/1.0"}
        if env_cfg["cf_gateway_token"]:
            gw_headers["Authorization"] = f"Bearer {env_cfg['cf_gateway_token']}"
        endpoints.append(
            ProviderEndpoint(
                name="cloudflare_ai_gateway",
                url=f"{env_cfg['cf_gateway_url'].rstrip('/')}/github/search/repositories?q={encoded_q}&per_page=3",
                headers=gw_headers,
            )
        )

    provider_name, raw_body = fetch_with_failover(endpoints, timeout_sec=DEFAULT_TIMEOUT_SEC)
    parsed = json.loads(raw_body)
    items: list[dict[str, Any]] = []
    for repo in parsed.get("items", []):
        lic = (repo.get("license") or {}).get("spdx_id") or ""
        items.append(
            {
                "title": repo.get("full_name", ""),
                "source_url": repo.get("html_url", ""),
                "license_spdx": lic,
                "raw_text": repo.get("description") or "MIT-licensed repository candidate.",
            }
        )
    return provider_name, items


def run_radar(
    dry_run: bool = True,
    branch_name: str = "sandbox/radar-daily-oss",
    event_out: Path = DEFAULT_EVENT_OUT,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
    digest_out: Path = DEFAULT_DIGEST_OUT,
) -> dict[str, Any]:
    """Execute radar collection, OWASP ASI06 sanitization, and sandbox PR event emission."""
    check_kill_switch()

    mode = "DRY_RUN"
    status = "OK"
    raw_items: list[dict[str, Any]]

    if dry_run:
        raw_items = get_deterministic_dry_run_items()
    else:
        try:
            mode, raw_items = collect_live_github_items()
            if not raw_items:
                mode = "LIVE_EMPTY_FALLBACK_DRY_RUN"
                raw_items = get_deterministic_dry_run_items()
        except CollectorNetworkError as exc:
            mode = f"DISCONNECTED_FALLBACK_DRY_RUN ({exc})"
            status = "DISCONNECTED"
            raw_items = get_deterministic_dry_run_items()

    sanitized_records: list[SanitizedRadarRecord] = []
    rejected: list[dict[str, str]] = []
    for item in raw_items:
        try:
            rec = sanitize_record(
                source_url=item["source_url"],
                license_spdx=item["license_spdx"],
                raw_text=item["raw_text"],
                title=item.get("title", ""),
            )
            sanitized_records.append(rec)
        except SanitizationError as exc:
            rejected.append({"title": str(item.get("title", "")), "reason": str(exc)})

    event_data = build_radar_pr_event(
        branch_name=branch_name,
        records=sanitized_records,
        changed_paths=["lanes/radar/radar_digest.json"],
    )
    emit_radar_pr_event(event_data, output_path=event_out, schema_path=schema_path)

    try:
        event_path_str = str(event_out.resolve().relative_to(REPO_ROOT.resolve()))
    except ValueError:
        event_path_str = str(event_out)

    digest = {
        "mode": mode,
        "status": status,
        "branch_name": branch_name,
        "accepted_count": len(sanitized_records),
        "rejected_count": len(rejected),
        "rejected": rejected,
        "event_path": event_path_str,
        "records": [
            {
                "source_url": r.source_url,
                "license_spdx": r.license_spdx,
                "asi06_sanitized": r.asi06_sanitized,
                "fact_summary_lines": list(r.fact_summary_lines),
            }
            for r in sanitized_records
        ],
    }
    digest_out.parent.mkdir(parents=True, exist_ok=True)
    digest_out.write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return digest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KAIP-OMEGA-FORGE LANE-RADAR Collector")
    parser.add_argument("--dry-run", action="store_true", help="Run deterministic offline dry-run")
    parser.add_argument("--live", action="store_true", help="Attempt read-only GitHub API query (8.0s timeout)")
    parser.add_argument("--branch", default="sandbox/radar-daily-oss", help="Target sandbox/* branch")
    args = parser.parse_args(argv)

    use_dry_run = True if (args.dry_run or not args.live) else False
    try:
        result = run_radar(dry_run=use_dry_run, branch_name=args.branch)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except KillSwitchError as exc:
        print(f"HALTED:{exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"ERROR:{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
