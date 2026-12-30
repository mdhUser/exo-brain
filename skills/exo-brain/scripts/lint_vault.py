#!/usr/bin/env python3
"""Deterministic zero-dependency linter & sanitizer for exo-brain knowledge base vaults.

Checks:
  1. Vault structure (inbox/, raw/, notes/, topics/, index.md, AGENTS.md)
  2. Work vault air-gap guard (blocks external public Git remotes when external_git_allowed=false)
  3. notes/ frontmatter schema, flat-directory hygiene, and allowed category enum
  4. raw/ frontmatter schema, uncompiled backlog, and bidirectional raw <-> notes provenance
  5. Binary size limits for Git-synced vaults
  6. Broken relative Markdown links across the vault
  7. index.md coverage for notes/ and topics/ (orphan detection)
  8. inbox/ pending backlog listing
  9. Secret & custom forbidden-pattern sanitization scan (auto-enabled for personal vaults)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple


DEFAULT_ALLOWED_CATEGORIES: Dict[str, List[str]] = {
    "work": ["work", "ops", "tech", "ai"],
    "personal": ["tech", "ai", "life", "reading", "other"],
}

PUBLIC_GIT_HOSTS = (
    "github.com",
    "gitlab.com",
    "bitbucket.org",
    "gitee.com",
    "codeberg.org",
)

BUILTIN_SECRET_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("AWS_ACCESS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GITHUB_TOKEN", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("OPENAI_OR_ANTHROPIC_KEY", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}\b")),
    ("SLACK_TOKEN", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("PRIVATE_KEY_HEADER", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
]

REQUIRED_NOTE_FIELDS = ("title", "date", "category", "tags", "status")
REQUIRED_RAW_FIELDS = ("title", "date", "source_type", "status", "compiled_to")
VALID_RAW_STATUSES = {"raw", "compiled"}


def strip_unquoted_comment(value: str) -> str:
    """Remove trailing `# comment` when outside single/double quotes."""
    in_single = False
    in_double = False
    for idx, ch in enumerate(value):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or value[idx - 1].isspace():
                return value[:idx].rstrip()
    return value.strip()


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and ((value[0] == '"' and value[-1] == '"') or (value[0] == "'" and value[-1] == "'")):
        return value[1:-1]
    return value


def parse_inline_list(raw: str) -> List[str]:
    inner = raw.strip()[1:-1].strip()
    if not inner:
        return []
    items: List[str] = []
    cur: List[str] = []
    in_single = False
    in_double = False
    for ch in inner:
        if ch == "'" and not in_double:
            in_single = not in_single
            cur.append(ch)
        elif ch == '"' and not in_single:
            in_double = not in_double
            cur.append(ch)
        elif ch == "," and not in_single and not in_double:
            item = unquote("".join(cur).strip())
            if item:
                items.append(item)
            cur = []
        else:
            cur.append(ch)
    tail = unquote("".join(cur).strip())
    if tail:
        items.append(tail)
    return items


def parse_frontmatter(text: str) -> Tuple[Dict[str, Any], str, bool]:
    """Parse lightweight YAML frontmatter using pure Python stdlib."""
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return {}, normalized, False

    end_match = re.search(r"\n---(?:\n|$)", normalized[4:])
    if not end_match:
        return {}, normalized, False

    fm_block = normalized[4 : 4 + end_match.start()]
    body = normalized[4 + end_match.end() :]
    data: Dict[str, Any] = {}
    current_list_key: Optional[str] = None

    for raw_line in fm_block.split("\n"):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        list_match = re.match(r"^\s*-\s+(.*)$", raw_line)
        if list_match and current_list_key is not None:
            item_val = unquote(strip_unquoted_comment(list_match.group(1)))
            if not isinstance(data.get(current_list_key), list):
                data[current_list_key] = []
            if item_val:
                data[current_list_key].append(item_val)
            continue

        kv_match = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", raw_line)
        if kv_match:
            key = kv_match.group(1).strip()
            val_raw = strip_unquoted_comment(kv_match.group(2))
            if val_raw == "":
                data[key] = ""
                current_list_key = key
            elif val_raw.startswith("[") and val_raw.endswith("]"):
                data[key] = parse_inline_list(val_raw)
                current_list_key = None
            else:
                data[key] = unquote(val_raw)
                current_list_key = None

    return data, body, True


def strip_code_regions(markdown_text: str) -> str:
    """Remove fenced code blocks and inline code spans before link extraction."""
    without_fences = re.sub(r"(?ms)^```[^\n]*\n.*?^```[ \t]*$", "", markdown_text)
    without_tildes = re.sub(r"(?ms)^~~~[^\n]*\n.*?^~~~[ \t]*$", "", without_fences)
    without_inline = re.sub(r"`[^`\n]+`", "", without_tildes)
    return without_inline


def extract_relative_links(markdown_text: str) -> List[str]:
    """Return relative file targets from Markdown links [text](target)."""
    cleaned = strip_code_regions(markdown_text)
    targets: List[str] = []
    for match in re.finditer(r"!?\[[^\]]*\]\(([^)]+)\)", cleaned):
        raw_target = match.group(1).strip()
        if not raw_target:
            continue
        if raw_target.startswith("<") and ">" in raw_target:
            raw_target = raw_target[1 : raw_target.index(">")].strip()
        else:
            # Strip optional Markdown link title: path/to/file.md "Title"
            raw_target = re.split(r'\s+["\']', raw_target, maxsplit=1)[0].strip()

        lower = raw_target.lower()
        if (
            not raw_target
            or raw_target.startswith("#")
            or lower.startswith(("http://", "https://", "mailto:", "tel:", "data:", "obsidian://", "vscode://"))
        ):
            continue

        path_part = raw_target.split("#", 1)[0].split("?", 1)[0].strip()
        if not path_part:
            continue
        targets.append(urllib.parse.unquote(path_part))
    return targets


def normalize_list_field(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def is_external_url(value: str) -> bool:
    return value.lower().startswith(("http://", "https://", "mailto:"))


def load_vault_config(vault_root: Path) -> Dict[str, Any]:
    cfg_path = vault_root / ".exo-brain.json"
    if cfg_path.exists():
        try:
            loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                return loaded
        except json.JSONDecodeError:
            return {"_invalid_json": True}
    return {
        "schema_version": 1,
        "vault_type": "unconfigured",
        "external_git_allowed": True,
        "max_raw_binary_mb": 5,
        "allowed_categories": ["work", "ops", "tech", "ai", "life", "reading", "other"],
        "forbidden_patterns": [],
    }


def check_work_git_remotes(vault_root: Path) -> List[Dict[str, str]]:
    issues: List[Dict[str, str]] = []
    git_config = vault_root / ".git" / "config"
    if not git_config.is_file():
        return issues
    text = git_config.read_text(encoding="utf-8", errors="ignore")
    for line in text.splitlines():
        m = re.match(r"^\s*url\s*=\s*(.+)$", line)
        if not m:
            continue
        url = m.group(1).strip()
        lower = url.lower()
        for host in PUBLIC_GIT_HOSTS:
            if host in lower:
                issues.append(
                    {
                        "code": "WORK_EXTERNAL_GIT",
                        "path": ".git/config",
                        "message": f"Work vault has external public Git remote ({host}): {url}",
                    }
                )
    return issues


def scan_sensitive_files(
    vault_root: Path,
    extra_patterns: Sequence[str],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]]]:
    findings: List[Dict[str, Any]] = []
    pattern_errors: List[Dict[str, str]] = []

    compiled_custom: List[Tuple[str, re.Pattern[str]]] = []
    for idx, pat in enumerate(extra_patterns):
        if not pat.strip():
            continue
        try:
            compiled_custom.append((f"FORBIDDEN_PATTERN_{idx + 1}", re.compile(pat, re.IGNORECASE)))
        except re.error as exc:
            pattern_errors.append(
                {
                    "code": "INVALID_REGEX",
                    "path": ".exo-brain.json",
                    "message": f"Invalid forbidden_patterns regex {pat!r}: {exc}",
                }
            )

    all_patterns = list(BUILTIN_SECRET_PATTERNS) + compiled_custom

    for path in sorted(vault_root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(vault_root)
        if ".git" in rel.parts or rel.as_posix() == ".exo-brain.json":
            continue
        # Only text-like files
        if path.suffix.lower() not in {".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".toml"}:
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line_no, line in enumerate(content.splitlines(), start=1):
            for rule_name, regex in all_patterns:
                if regex.search(line):
                    findings.append(
                        {
                            "code": "SENSITIVE_MATCH",
                            "path": rel.as_posix(),
                            "line": line_no,
                            "rule": rule_name,
                            "message": f"Potential sensitive match ({rule_name}) at {rel.as_posix()}:{line_no} [redacted]",
                        }
                    )
                    break
    return findings, pattern_errors


def lint_vault(
    vault_root: Path,
    check_sensitive: bool = False,
    extra_forbidden: Sequence[str] = (),
) -> Dict[str, Any]:
    vault_root = vault_root.expanduser().resolve()
    errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []

    if not vault_root.is_dir():
        return {
            "vault": str(vault_root),
            "vault_type": "unknown",
            "ok": False,
            "errors": [{"code": "VAULT_NOT_FOUND", "path": str(vault_root), "message": "Vault directory does not exist"}],
            "warnings": [],
            "stats": {},
            "backlog": {"inbox": [], "uncompiled_raw": []},
        }

    cfg = load_vault_config(vault_root)
    if cfg.get("_invalid_json"):
        errors.append(
            {
                "code": "INVALID_CONFIG",
                "path": ".exo-brain.json",
                "message": ".exo-brain.json is not valid JSON",
            }
        )
        cfg = {
            "vault_type": "personal",
            "external_git_allowed": True,
            "max_raw_binary_mb": 5,
            "allowed_categories": DEFAULT_ALLOWED_CATEGORIES["personal"],
            "forbidden_patterns": [],
        }

    vault_type = str(cfg.get("vault_type", "personal"))
    external_git_allowed = bool(cfg.get("external_git_allowed", vault_type == "personal"))
    max_binary_mb = float(cfg.get("max_raw_binary_mb", 5 if vault_type == "personal" else 20))
    allowed_categories = set(cfg.get("allowed_categories", DEFAULT_ALLOWED_CATEGORIES.get(vault_type, [])))
    forbidden_patterns = list(cfg.get("forbidden_patterns", [])) + list(extra_forbidden)

    # 1. Structure checks
    for req_dir in ("inbox", "raw", "notes", "topics"):
        if not (vault_root / req_dir).is_dir():
            errors.append(
                {
                    "code": "MISSING_DIR",
                    "path": req_dir,
                    "message": f"Required directory '{req_dir}/' is missing",
                }
            )
    for req_file in ("index.md", "AGENTS.md"):
        if not (vault_root / req_file).is_file():
            errors.append(
                {
                    "code": "MISSING_FILE",
                    "path": req_file,
                    "message": f"Required file '{req_file}' is missing",
                }
            )

    # 2. Work vault external Git remote guard
    if not external_git_allowed:
        errors.extend(check_work_git_remotes(vault_root))

    # 3. Parse notes/
    notes_dir = vault_root / "notes"
    note_files: List[Path] = []
    note_sources_to_raw: Dict[str, Set[str]] = {}
    if notes_dir.is_dir():
        for p in sorted(notes_dir.rglob("*.md")):
            if p.name.lower() == "readme.md":
                continue
            note_files.append(p)
            rel = p.relative_to(vault_root).as_posix()
            if p.parent != notes_dir:
                warnings.append(
                    {
                        "code": "NON_FLAT_NOTE",
                        "path": rel,
                        "message": f"Note '{rel}' is nested in a subdirectory; keep notes/ flat and classify via frontmatter category",
                    }
                )
            text = p.read_text(encoding="utf-8", errors="ignore")
            fm, _, has_fm = parse_frontmatter(text)
            if not has_fm:
                errors.append(
                    {
                        "code": "MISSING_FRONTMATTER",
                        "path": rel,
                        "message": f"Note '{rel}' is missing YAML frontmatter",
                    }
                )
                continue

            for field in REQUIRED_NOTE_FIELDS:
                val = fm.get(field)
                if val is None or val == "" or (isinstance(val, list) and len(val) == 0):
                    errors.append(
                        {
                            "code": "MISSING_NOTE_FIELD",
                            "path": rel,
                            "message": f"Note '{rel}' is missing required frontmatter field '{field}'",
                        }
                    )

            cat = str(fm.get("category", "")).strip()
            if cat and allowed_categories and cat not in allowed_categories:
                errors.append(
                    {
                        "code": "INVALID_CATEGORY",
                        "path": rel,
                        "message": f"Note '{rel}' has disallowed category '{cat}' for {vault_type} vault (allowed: {', '.join(sorted(allowed_categories))})",
                    }
                )

            sources = normalize_list_field(fm.get("sources"))
            raw_refs: Set[str] = set()
            for src in sources:
                if is_external_url(src):
                    continue
                target = (vault_root / src).resolve()
                if not target.exists():
                    errors.append(
                        {
                            "code": "BROKEN_SOURCE",
                            "path": rel,
                            "message": f"Note '{rel}' references missing source '{src}'",
                        }
                    )
                elif src.startswith("raw/"):
                    raw_refs.add(Path(src).as_posix())
            if raw_refs:
                note_sources_to_raw[rel] = raw_refs

    # 4. Parse raw/ and verify bidirectional provenance
    raw_dir = vault_root / "raw"
    raw_files: List[Path] = []
    uncompiled_raw: List[str] = []
    raw_compiled_to: Dict[str, Set[str]] = {}
    raw_statuses: Dict[str, str] = {}

    if raw_dir.is_dir():
        for p in sorted(raw_dir.rglob("*.md")):
            if p.name.lower() == "readme.md":
                continue
            raw_files.append(p)
            rel = p.relative_to(vault_root).as_posix()
            text = p.read_text(encoding="utf-8", errors="ignore")
            fm, _, has_fm = parse_frontmatter(text)
            if not has_fm:
                errors.append(
                    {
                        "code": "MISSING_RAW_FRONTMATTER",
                        "path": rel,
                        "message": f"Raw source '{rel}' is missing YAML frontmatter",
                    }
                )
                continue

            for field in REQUIRED_RAW_FIELDS:
                if field not in fm or (field != "compiled_to" and fm.get(field) in ("", None)):
                    errors.append(
                        {
                            "code": "MISSING_RAW_FIELD",
                            "path": rel,
                            "message": f"Raw source '{rel}' is missing required frontmatter field '{field}'",
                        }
                    )

            status = str(fm.get("status", "")).strip()
            raw_statuses[rel] = status
            if status and status not in VALID_RAW_STATUSES:
                errors.append(
                    {
                        "code": "INVALID_RAW_STATUS",
                        "path": rel,
                        "message": f"Raw source '{rel}' has invalid status '{status}' (expected: raw or compiled)",
                    }
                )
            elif status == "raw":
                uncompiled_raw.append(rel)

            compiled_targets = normalize_list_field(fm.get("compiled_to"))
            if status == "compiled" and not compiled_targets:
                warnings.append(
                    {
                        "code": "COMPILED_WITHOUT_TARGETS",
                        "path": rel,
                        "message": f"Raw source '{rel}' has status=compiled but compiled_to is empty",
                    }
                )

            target_set: Set[str] = set()
            for target_rel in compiled_targets:
                norm_target = Path(target_rel).as_posix()
                target_path = (vault_root / norm_target).resolve()
                if not target_path.exists():
                    errors.append(
                        {
                            "code": "BROKEN_COMPILED_TO",
                            "path": rel,
                            "message": f"Raw source '{rel}' compiled_to target '{norm_target}' does not exist",
                        }
                    )
                else:
                    target_set.add(norm_target)
            raw_compiled_to[rel] = target_set

    # Bidirectional check: raw.compiled_to <-> note.sources
    for raw_rel, targets in raw_compiled_to.items():
        for note_rel in sorted(targets):
            if note_rel.startswith("notes/") and raw_rel not in note_sources_to_raw.get(note_rel, set()):
                warnings.append(
                    {
                        "code": "ONE_WAY_PROVENANCE",
                        "path": raw_rel,
                        "message": f"Raw '{raw_rel}' lists '{note_rel}' in compiled_to, but '{note_rel}' does not list '{raw_rel}' in sources",
                    }
                )

    for note_rel, raw_refs in note_sources_to_raw.items():
        for raw_rel in sorted(raw_refs):
            if raw_rel in raw_compiled_to:
                if note_rel not in raw_compiled_to[raw_rel]:
                    warnings.append(
                        {
                            "code": "ONE_WAY_PROVENANCE",
                            "path": note_rel,
                            "message": f"Note '{note_rel}' cites '{raw_rel}' in sources, but '{raw_rel}' does not list '{note_rel}' in compiled_to",
                        }
                    )
                if raw_statuses.get(raw_rel) == "raw":
                    warnings.append(
                        {
                            "code": "RAW_STATUS_NOT_UPDATED",
                            "path": raw_rel,
                            "message": f"Raw '{raw_rel}' is cited by '{note_rel}' but still has status: raw (expected compiled)",
                        }
                    )

    # 5. Binary size limit check
    max_bytes = int(max_binary_mb * 1024 * 1024)
    for p in sorted(vault_root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(vault_root)
        if ".git" in rel.parts:
            continue
        try:
            size = p.stat().st_size
        except OSError:
            continue
        if size > max_bytes:
            issue = {
                "code": "FILE_TOO_LARGE",
                "path": rel.as_posix(),
                "message": f"File '{rel.as_posix()}' is {size / (1024 * 1024):.2f} MB (limit: {max_binary_mb:g} MB)",
            }
            if vault_type == "personal":
                errors.append(issue)
            else:
                warnings.append(issue)

    # 6. Broken relative links across markdown files
    for p in sorted(vault_root.rglob("*.md")):
        rel = p.relative_to(vault_root)
        if ".git" in rel.parts:
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        for target in extract_relative_links(text):
            resolved = (p.parent / target).resolve()
            if not resolved.exists():
                errors.append(
                    {
                        "code": "BROKEN_LINK",
                        "path": rel.as_posix(),
                        "message": f"Broken relative link '({target})' in '{rel.as_posix()}'",
                    }
                )

    # 7. index.md coverage for notes/ and topics/
    topics_dir = vault_root / "topics"
    topic_files = (
        [p for p in sorted(topics_dir.rglob("*.md")) if p.name.lower() != "readme.md"]
        if topics_dir.is_dir()
        else []
    )
    index_path = vault_root / "index.md"
    if index_path.is_file():
        index_text = index_path.read_text(encoding="utf-8", errors="ignore")
        indexed_paths = {
            (vault_root / t).resolve()
            for t in extract_relative_links(index_text)
        }
        for p in note_files + topic_files:
            if p.resolve() not in indexed_paths:
                rel = p.relative_to(vault_root).as_posix()
                warnings.append(
                    {
                        "code": "UNINDEXED_FILE",
                        "path": rel,
                        "message": f"File '{rel}' is not linked in index.md",
                    }
                )

    # 8. inbox/ backlog
    inbox_dir = vault_root / "inbox"
    inbox_items: List[str] = []
    if inbox_dir.is_dir():
        for p in sorted(inbox_dir.rglob("*")):
            if not p.is_file():
                continue
            if p.name.startswith(".") or p.name.lower() == "readme.md":
                continue
            inbox_items.append(p.relative_to(vault_root).as_posix())

    # 9. Sensitive data / sanitization scan
    should_scan_sensitive = check_sensitive or vault_type == "personal" or bool(extra_forbidden)
    if should_scan_sensitive:
        sens_findings, pat_errors = scan_sensitive_files(vault_root, forbidden_patterns)
        errors.extend(pat_errors)
        errors.extend(sens_findings)

    return {
        "vault": str(vault_root),
        "vault_type": vault_type,
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "notes": len(note_files),
            "topics": len(topic_files),
            "raw": len(raw_files),
            "uncompiled_raw": len(uncompiled_raw),
            "inbox": len(inbox_items),
            "errors": len(errors),
            "warnings": len(warnings),
        },
        "backlog": {
            "inbox": inbox_items,
            "uncompiled_raw": uncompiled_raw,
        },
    }


def format_markdown(reports: Sequence[Dict[str, Any]]) -> str:
    lines: List[str] = ["# exo-brain Vault Lint Report", ""]
    lines.append("| Vault | Type | Notes | Topics | Raw (Uncompiled) | Inbox | Errors | Warnings | Status |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
    for r in reports:
        s = r.get("stats", {})
        status = "PASS" if r["ok"] and s.get("warnings", 0) == 0 else ("WARN" if r["ok"] else "FAIL")
        raw_cell = f"{s.get('raw', 0)} ({s.get('uncompiled_raw', 0)})"
        lines.append(
            f"| `{r['vault']}` | `{r['vault_type']}` | {s.get('notes', 0)} | {s.get('topics', 0)} | "
            f"{raw_cell} | {s.get('inbox', 0)} | {s.get('errors', 0)} | {s.get('warnings', 0)} | **{status}** |"
        )
    lines.append("")

    for r in reports:
        has_details = (
            r["errors"]
            or r["warnings"]
            or r["backlog"]["inbox"]
            or r["backlog"]["uncompiled_raw"]
        )
        if not has_details:
            continue
        lines.append(f"## {r['vault']} (`{r['vault_type']}`)")
        lines.append("")
        if r["errors"]:
            lines.append("### Errors")
            for e in r["errors"]:
                lines.append(f"- **[{e['code']}]** {e['message']}")
            lines.append("")
        if r["warnings"]:
            lines.append("### Warnings")
            for w in r["warnings"]:
                lines.append(f"- **[{w['code']}]** {w['message']}")
            lines.append("")
        if r["backlog"]["inbox"]:
            lines.append("### Inbox Backlog")
            for item in r["backlog"]["inbox"]:
                lines.append(f"- `{item}`")
            lines.append("")
        if r["backlog"]["uncompiled_raw"]:
            lines.append("### Uncompiled Raw Sources (`status: raw`)")
            for item in r["backlog"]["uncompiled_raw"]:
                lines.append(f"- `{item}`")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lint and sanitize one or more exo-brain knowledge base vaults."
    )
    parser.add_argument(
        "--vault",
        action="append",
        required=True,
        help="Path to a vault root (repeatable for dual-vault audits).",
    )
    parser.add_argument(
        "--format",
        choices=["markdown", "json"],
        default="markdown",
        help="Output format (default: markdown).",
    )
    parser.add_argument(
        "--check-sensitive",
        action="store_true",
        help="Force sensitive-data & forbidden-pattern scanning (auto-enabled on personal vaults).",
    )
    parser.add_argument(
        "--extra-forbidden",
        default="",
        help="Comma-separated additional regex patterns to block during sensitive scan.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if any error is found.",
    )
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    extra = [p.strip() for p in args.extra_forbidden.split(",") if p.strip()] if args.extra_forbidden else []

    reports = [
        lint_vault(Path(v), check_sensitive=args.check_sensitive, extra_forbidden=extra)
        for v in args.vault
    ]

    if args.format == "json":
        overall_ok = all(r["ok"] for r in reports)
        print(json.dumps({"ok": overall_ok, "reports": reports}, indent=2, ensure_ascii=False))
    else:
        print(format_markdown(reports), end="")

    if args.strict and not all(r["ok"] for r in reports):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
