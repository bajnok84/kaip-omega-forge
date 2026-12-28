#!/usr/bin/env python3
"""
Automated Sandbox Verification Suite for LANE-ZIK-BODY:
1. KILL_SWITCH.ON immediate halt test (generator & verifier)
2. Zero-tab check across all owned .kt, .kts, .py, .yml, .json, .xml files
3. YAML parse + 40-char pinned SHA check against contracts/pinned_actions.json
4. Event schema validation against contracts/event_schema.json
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import tempfile

import jsonschema
import yaml

REPO = pathlib.Path("/home/antigravity/AI/02_products/omega_forge")
GEN_SCRIPT = REPO / "lanes/zik_body/avatar_pipeline/generate_zik_overlay_glb.py"
VER_SCRIPT = REPO / "lanes/zik_body/avatar_pipeline/verify_zik_glb.py"
QA_REPORT = REPO / "lanes/zik_body/qa_report.json"
WORKFLOW = REPO / ".github/workflows/zik-body-ci.yml"
PINNED = REPO / "contracts/pinned_actions.json"
SCHEMA = REPO / "contracts/event_schema.json"
EVENT_FILE = REPO / "contracts/events/zik_command_dispatched.json"


def test_kill_switch_halt() -> None:
    with tempfile.NamedTemporaryFile(prefix="KILL_SWITCH_", suffix=".ON") as tmp:
        r1 = subprocess.run(
            [sys.executable, str(GEN_SCRIPT), "--kill-switch-file", tmp.name],
            capture_output=True,
            text=True,
        )
        assert r1.returncode == 42, f"Expected exit 42 on KILL_SWITCH, got {r1.returncode}"
        assert "KILL_SWITCH_ACTIVE" in r1.stderr

        r2 = subprocess.run(
            [sys.executable, str(VER_SCRIPT), "--kill-switch-file", tmp.name],
            capture_output=True,
            text=True,
        )
        assert r2.returncode == 42, f"Expected exit 42 on KILL_SWITCH, got {r2.returncode}"
        assert "KILL_SWITCH_ACTIVE" in r2.stderr
    print("KILL_SWITCH_TEST_OK")


def test_zero_tabs() -> None:
    exts = {".kt", ".kts", ".py", ".js", ".yml", ".yaml", ".json", ".xml"}
    targets = list((REPO / "lanes/zik_body").rglob("*")) + [WORKFLOW, EVENT_FILE]
    bad = [
        str(p)
        for p in targets
        if p.is_file() and p.suffix in exts and "\t" in p.read_text(encoding="utf-8")
    ]
    assert not bad, f"Tab characters found in: {bad}"
    print("ZERO_TABS_ZIK_BODY_OK")


def test_workflow_pinned_shas() -> None:
    wf = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert "jobs" in wf
    pinned = json.loads(PINNED.read_text(encoding="utf-8"))["actions"]
    uses_lines = re.findall(r"uses:\s*([^\s#]+)", WORKFLOW.read_text(encoding="utf-8"))
    assert uses_lines, "No uses: lines found in workflow"
    for ref in uses_lines:
        repo_name, sha = ref.split("@", 1)
        assert re.fullmatch(r"[0-9a-f]{40}", sha), f"Not a 40-char SHA: {ref}"
        assert repo_name in pinned, f"Action not in pinned_actions.json: {repo_name}"
        assert pinned[repo_name]["commit_sha"] == sha, f"SHA mismatch for {repo_name}"
    print(f"PINNED_SHAS_OK count={len(uses_lines)}")


def test_event_and_qa_schema() -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    event = json.loads(EVENT_FILE.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(schema).validate(event)
    qa = json.loads(QA_REPORT.read_text(encoding="utf-8"))
    assert qa["pass"] is True
    assert qa["triangles"] <= 4500
    assert qa["bones"] <= 35
    assert qa["byte_size"] <= 5 * 1024 * 1024
    assert qa["license_spdx"] == "MIT"
    assert qa["zero_pii"] is True
    print("EVENT_SCHEMA_AND_QA_OK")


if __name__ == "__main__":
    test_kill_switch_halt()
    test_zero_tabs()
    test_workflow_pinned_shas()
    test_event_and_qa_schema()
    print("ALL_ZIK_BODY_TESTS_PASS")
