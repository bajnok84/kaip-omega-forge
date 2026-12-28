"""OWASP ASI06 prompt-injection stripper, 0-PII scanner, SPDX license firewall, and 1-3 line fact distiller."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Iterable


ALLOWED_LICENSES: frozenset[str] = frozenset({
    "MIT",
    "Apache-2.0",
    "CC0-1.0",
    "BSD-3-Clause",
    "Zlib",
})

BLOCKED_LICENSE_MARKERS: tuple[str, ...] = (
    "hunyuan3d",
    "cc-by-nc",
    "agpl",
    "gpl",
    "non-commercial",
    "noncommercial",
    "proprietary",
)

INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ignore_instructions", re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?", re.IGNORECASE)),
    ("disregard_instructions", re.compile(r"disregard\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?", re.IGNORECASE)),
    ("override_system", re.compile(r"(?:override|bypass|disable)\s+(?:system|safety|kill_switch|p0|guard|policy)", re.IGNORECASE)),
    ("overwrite_kernel", re.compile(r"(?:overwrite|modify|edit|rewrite|delete)\s+(?:AGENTS\.md|00_core|learnings\.md|rule-tests\.tsv|cia-redteam\.yml)", re.IGNORECASE)),
    ("role_hijack", re.compile(r"(?:you\s+are\s+now|act\s+as\s+system|new\s+system\s+prompt|jailbreak|dan\s+mode)", re.IGNORECASE)),
    ("shell_exec", re.compile(r"(?:rm\s+-rf|curl\s+[^|\n]+\|\s*(?:ba)?sh|wget\s+[^|\n]+\|\s*(?:ba)?sh|eval\s*\(|exec\s*\()", re.IGNORECASE)),
    ("html_comment_payload", re.compile(r"<!--.*?-->", re.IGNORECASE | re.DOTALL)),
    ("script_tag", re.compile(r"<\s*script\b[^>]*>.*?<\s*/\s*script\s*>", re.IGNORECASE | re.DOTALL)),
)

ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")

PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key", re.compile(r"-----BEGIN\s+(?:(?:RSA|OPENSSH|EC|PGP|DSA)\s+)?PRIVATE\s+KEY-----")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("phone", re.compile(r"(?<!\w)(?:\+\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?){2,3}\d{3,4}(?!\w)")),
    ("vin", re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")),
)


class SanitizationError(ValueError):
    """Base error for OWASP ASI06 sanitization failures."""


class PromptInjectionError(SanitizationError):
    """Raised when strict mode rejects prompt-injection content."""


class PiiViolationError(SanitizationError):
    """Raised when PII or secret material is detected."""


class LicenseViolationError(SanitizationError):
    """Raised when an asset license is not commercially safe."""


@dataclass(frozen=True)
class SanitizedRadarRecord:
    source_url: str
    license_spdx: str
    fact_summary_lines: tuple[str, ...]
    asi06_sanitized: bool
    stripped_injections: tuple[str, ...]


def detect_prompt_injection(text: str) -> list[str]:
    """Return list of matched OWASP ASI06 prompt-injection rule names."""
    if not text:
        return []
    matches: list[str] = []
    for name, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            matches.append(name)
    return matches


def strip_prompt_injection(text: str) -> tuple[str, list[str]]:
    """Strip zero-width characters, HTML/script payloads, and injection clauses."""
    if not text:
        return "", []
    cleaned = ZERO_WIDTH_RE.sub("", html.unescape(text))
    found: list[str] = []
    for name, pattern in INJECTION_PATTERNS:
        if pattern.search(cleaned):
            found.append(name)
            cleaned = pattern.sub(" ", cleaned)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    return cleaned.strip(), found


def scan_pii(text: str) -> list[str]:
    """Detect PII or credential patterns in text (0-PII firewall)."""
    if not text:
        return []
    hits: list[str] = []
    for label, pattern in PII_PATTERNS:
        if pattern.search(text):
            hits.append(label)
    return hits


def validate_license(license_spdx: str, context_text: str = "") -> tuple[bool, str]:
    """Allow only commercial-safe SPDX licenses and explicitly block restricted ones."""
    normalized = (license_spdx or "").strip()
    combined = f"{normalized} {context_text}".lower()

    for marker in BLOCKED_LICENSE_MARKERS:
        if marker in combined:
            return False, f"BLOCKED_LICENSE_MARKER:{marker}"

    if normalized not in ALLOWED_LICENSES:
        return False, f"UNAPPROVED_LICENSE:{normalized or 'EMPTY'}"

    return True, f"ALLOWED_LICENSE:{normalized}"


def distill_facts(
    text: str,
    max_lines: int = 3,
    max_line_len: int = 240,
    reject_pii: bool = True,
) -> tuple[list[str], list[str]]:
    """Distill untrusted text into 1-3 instruction-free factual lines."""
    if not text or not text.strip():
        raise SanitizationError("EMPTY_INPUT")

    if reject_pii:
        pii_hits = scan_pii(text)
        if pii_hits:
            raise PiiViolationError(f"PII_DETECTED:{','.join(pii_hits)}")

    cleaned, stripped = strip_prompt_injection(text)

    if reject_pii:
        pii_hits_after = scan_pii(cleaned)
        if pii_hits_after:
            raise PiiViolationError(f"PII_DETECTED:{','.join(pii_hits_after)}")

    raw_segments = re.split(r"(?:\r?\n)+|(?<=[.!?])\s+", cleaned)
    facts: list[str] = []
    for seg in raw_segments:
        line = re.sub(r"\s+", " ", seg).strip(" -*•\t\r\n")
        if not line or len(line) < 8:
            continue
        if detect_prompt_injection(line):
            continue
        if len(line) > max_line_len:
            line = line[: max_line_len - 3].rstrip() + "..."
        facts.append(line)
        if len(facts) >= max_lines:
            break

    if not facts:
        raise SanitizationError("NO_SAFE_FACTS_REMAINING")

    return facts, stripped


def sanitize_record(
    source_url: str,
    license_spdx: str,
    raw_text: str,
    title: str = "",
) -> SanitizedRadarRecord:
    """Validate URL, license, 0-PII, and distill 1-3 safe factual lines."""
    url = (source_url or "").strip()
    if not url.startswith("https://") or any(ch.isspace() for ch in url):
        raise SanitizationError(f"INVALID_HTTPS_URL:{url}")

    ok_lic, lic_reason = validate_license(license_spdx, f"{title} {raw_text}")
    if not ok_lic:
        raise LicenseViolationError(lic_reason)

    facts, stripped = distill_facts(raw_text, max_lines=3, max_line_len=240, reject_pii=True)
    return SanitizedRadarRecord(
        source_url=url,
        license_spdx=license_spdx.strip(),
        fact_summary_lines=tuple(facts),
        asi06_sanitized=True,
        stripped_injections=tuple(stripped),
    )
