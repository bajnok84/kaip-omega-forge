"""Sandbox PR & Kernel Guard (P0-2 / P0-4): enforces sandbox/* branch and touches_kernel=false."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

from .asi06_sanitizer import SanitizedRadarRecord

SANDBOX_BRANCH_RE = re.compile(r"^sandbox/[a-z0-9][a-z0-9-]{1,78}$")

FORBIDDEN_KERNEL_PATHS: tuple[str, ...] = (
    "AGENTS.md",
    "contracts/",
    "lanes/cia_redteam/",
    "kaip-kozpont",
    "00_core/",
    ".github/workflows/cia-redteam.yml",
    "P0",
)


class KernelGuardError(ValueError):
    """Raised when a radar PR proposal targets a forbidden branch or kernel path."""


def validate_sandbox_branch(branch_name: str) -> str:
    """Validate that branch_name strictly matches ^sandbox/[a-z0-9-]+$ (min 2 chars)."""
    branch = (branch_name or "").strip()
    if not SANDBOX_BRANCH_RE.match(branch):
        raise KernelGuardError(f"INVALID_SANDBOX_BRANCH:{branch}")
    return branch


def assert_no_kernel_paths(changed_paths: Iterable[str]) -> bool:
    """Reject any path touching AGENTS.md, contracts/, lanes/cia_redteam/, kaip-kozpont, 00_core/, or P0 rules."""
    for raw_path in changed_paths:
        norm = raw_path.strip().removeprefix("./").lstrip("/")
        for forbidden in FORBIDDEN_KERNEL_PATHS:
            if forbidden in norm or norm.startswith(forbidden):
                raise KernelGuardError(f"KERNEL_PATH_BLOCKED:{norm}")
    return False


def build_radar_pr_event(
    branch_name: str,
    records: Sequence[SanitizedRadarRecord],
    changed_paths: Iterable[str] = (),
    trace_id: str | None = None,
    event_id: str | None = None,
) -> dict:
    """Construct a schema-valid radar.pr.proposed event envelope."""
    valid_branch = validate_sandbox_branch(branch_name)
    touches_kernel = assert_no_kernel_paths(changed_paths)

    if not records:
        raise KernelGuardError("NO_SANITIZED_RECORDS")

    primary = records[0]
    source_urls = [r.source_url for r in records[:20]]
    fact_lines = list(primary.fact_summary_lines[:3])

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    eid = event_id or f"radar-pr-{uuid.uuid4().hex[:12]}"
    tid = trace_id or f"trace-radar-{uuid.uuid4().hex[:12]}"

    return {
        "schema_version": "1.0.0",
        "event_id": eid,
        "event_type": "radar.pr.proposed",
        "producer_lane": "LANE-RADAR",
        "timestamp_utc": now_utc,
        "trace_id": tid,
        "payload": {
            "branch_name": valid_branch,
            "source_urls": source_urls,
            "license_spdx": primary.license_spdx,
            "asi06_sanitized": True,
            "fact_summary_lines": fact_lines,
            "touches_kernel": touches_kernel,
        },
    }


def emit_radar_pr_event(
    event_data: dict,
    output_path: Path,
    schema_path: Path | None = None,
) -> Path:
    """Validate (when schema_path provided) and write radar_pr_proposed.json with zero tabs."""
    if event_data.get("payload", {}).get("touches_kernel") is not False:
        raise KernelGuardError("TOUCHES_KERNEL_MUST_BE_FALSE")

    if schema_path is not None:
        import jsonschema

        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.Draft202012Validator(schema).validate(event_data)

    serialized = json.dumps(event_data, indent=2, ensure_ascii=False) + "\n"
    if "\t" in serialized:
        raise KernelGuardError("TAB_DETECTED_IN_EVENT_JSON")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(serialized, encoding="utf-8")
    return output_path
