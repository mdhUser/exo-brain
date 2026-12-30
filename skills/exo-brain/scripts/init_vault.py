#!/usr/bin/env python3
"""Initialize local-first exo-brain knowledge base vaults (personal, work, or dual).

Pure Python standard library (Python 3.9+), zero external dependencies.
Non-destructive by default: existing files are preserved unless --force is passed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple


DEFAULT_CATEGORIES: Dict[str, List[str]] = {
    "work": ["work", "ops", "tech", "ai"],
    "personal": ["tech", "ai", "life", "reading", "other"],
}


def today_str() -> str:
    return dt.date.today().isoformat()


def render_raw_readme(vault_type: str, lang: str) -> str:
    if lang == "zh":
        if vault_type == "work":
            scope_note = (
                "- 严禁存放密钥、Token、密码、账号凭据或真实用户 PII。\n"
                "- 本库为公司内部工作库，**严禁推至外部个人 GitHub**；与公司无关的外部文章/论文请放入个人库 `raw/`。"
            )
            typical = "长文剪藏、会议逐字稿、核心方案/评审/故障原始快照、规范原文"
            source_types = "article | paper | meeting | doc | incident | thread | book"
        else:
            scope_note = (
                "- **严禁放入任何公司内部资料**、密钥/Token 或个人隐私（PII）。\n"
                "- 为保持 Git 仓库轻量，**不提交超过 5 MB 的 PDF/音视频等二进制大文件**；长文档优先保存为纯 Markdown/纯文本剪藏，或记录原文 URL + 关键段落摘录。"
            )
            typical = "长文/技术博客剪藏、论文摘录、视频/播客逐字稿、书摘原文"
            source_types = "article | paper | podcast | video | book | thread"

        return f"""# 原始资料层（raw）使用规范

本目录存放**不可变的原始参考资料**（只增不改），用于为 `notes/` 中的提炼笔记提供可回溯的原始证据链。

## 1. 什么放 `raw/`，什么放 `inbox/`

| 目录 | 定位 | 典型内容 | 生命周期 |
| --- | --- | --- | --- |
| `inbox/` | 临时收件箱 | 零散想法、随手贴的链接、待整理碎片 | 整理进 `notes/` 后清空 |
| `raw/` | 不可变原文归档 | {typical} | **只增不改**，长期保留 |

> 简短的对话结论或随手笔记不必强塞 `raw/`，直接进 `inbox/` 或 `notes/`；值得以后反复回查原话、信息密度高的完整原文才存进 `raw/`。

## 2. 安全与体积边界

{scope_note}

## 3. 命名与 Frontmatter 模板

文件名统一：`YYYY-MM-DD-<short-slug>.md`（小写英文连字符）：

```yaml
---
title: 原文标题
date: {today_str()}
source_type: article    # {source_types}
source_url: ""          # 原文 URL（无则留空）
author: ""              # 可选
status: raw             # raw（待提炼）| compiled（已提炼至 notes/）
compiled_to: []         # 对应笔记相对路径，如 ["notes/xxx.md"]
---
```

## 4. 提炼与溯源规则

1. **只增不改**：Agent 提炼完成后，仅可更新 `raw/` 文件 frontmatter 中的 `status` 与 `compiled_to`，**不得改写或删减正文原文**。
2. **双向回链**：提炼出的 `notes/` 笔记须在 frontmatter 写入 `sources: [raw/YYYY-MM-DD-xxx.md]`，正文中未经原文证实的延伸推断显式标注 `【推断】`，未核实项标注 `【待确认】`。
"""

    # English version
    if vault_type == "work":
        scope_note = (
            "- Never store secrets, tokens, passwords, credentials, or real user PII.\n"
            "- This is a company-internal Work Vault. **Never push it to an external personal GitHub repository**; store non-company articles/papers in your Personal Vault instead."
        )
        typical = "Long-form clippings, meeting transcripts, design/review/incident raw snapshots, reference specs"
        source_types = "article | paper | meeting | doc | incident | thread | book"
    else:
        scope_note = (
            "- **Never store company-internal information**, secrets, tokens, or sensitive PII.\n"
            "- To keep Git lightweight, **do not commit binary files larger than 5 MB** (PDFs, audio, video); save Markdown/text clippings or excerpts + `source_url` instead."
        )
        typical = "Technical articles, paper excerpts, podcast/video transcripts, book highlights"
        source_types = "article | paper | podcast | video | book | thread"

    return f"""# Raw Sources Layer (`raw/`)

This folder holds **immutable original source materials** (append-only) to provide a verifiable provenance trail for synthesized notes in `notes/`.

## 1. `raw/` vs `inbox/`

| Folder | Role | Typical Content | Lifecycle |
| --- | --- | --- | --- |
| `inbox/` | Ephemeral inbox | Quick thoughts, links, unverified snippets | Clear after triaging into `notes/` |
| `raw/` | Immutable source archive | {typical} | **Append-only**; keep for long-term verification |

> Short takeaways or ad-hoc chat conclusions do not need a `raw/` copy — put them directly in `inbox/` or `notes/`. Use `raw/` for longer sources you may want to re-check verbatim later.

## 2. Security & Size Boundaries

{scope_note}

## 3. Naming & Frontmatter Template

Use `YYYY-MM-DD-<short-kebab-slug>.md`:

```yaml
---
title: Original Source Title
date: {today_str()}
source_type: article    # {source_types}
source_url: ""          # Original URL or reference (optional)
author: ""              # Optional
status: raw             # raw (uncompiled) | compiled (synthesized into notes/)
compiled_to: []         # Relative paths, e.g. ["notes/example.md"]
---
```

## 4. Synthesis & Provenance Rules

1. **Read-only body**: After synthesis, agents may update only `status` and `compiled_to` in frontmatter — **never rewrite or trim the source body**.
2. **Bidirectional links**: Compiled notes in `notes/` must include `sources: [raw/YYYY-MM-DD-xxx.md]` in frontmatter, mark extrapolations `[Inferred]`, and mark unverified facts `[TBD]`.
"""


def render_agents_md(vault_type: str, lang: str, categories: List[str]) -> str:
    cat_str = " / ".join(f"`{c}`" for c in categories)

    if lang == "zh":
        if vault_type == "work":
            title = "# AGENTS.md — 工作知识库协作规范（本地优先 / 可选企业内网镜像）"
            intro = "本仓库为本地工作知识库（仅存放公司工作相关技术与业务沉淀）。所有进入本仓库协助阅读、整理或巡检的 AI Agent 请严格遵守以下规范。"
            sec_rules = (
                "- **严禁连接或推送到外部个人 GitHub / 公网代码托管平台**（`.exo-brain.json` 中 `external_git_allowed: false`）。如需云端/移动端访问，仅同步至公司授权内网工具（如企业飞书个人空间、Confluence、内部 GitLab）。\n"
                "- 严禁写入任何密钥、Token、密码、账号凭据或真实用户隐私数据（PII）。\n"
                "- 纯个人、与公司业务完全无关的通用知识请写入独立隔离的个人知识库，不混入本库。"
            )
            cat_note = f"本库允许的 `category` 枚举：{cat_str}（`life` / `reading` / `other` 仅限个人库）。"
            sync_step = "如配置了企业内网 Wiki 镜像，核对本地与远端内容是否漂移并按需同步（严禁推到外部个人 GitHub）。"
        else:
            title = "# AGENTS.md — 个人通用知识库协作规范"
            intro = "本仓库是纯个人、与任何公司业务无关的通用知识库。所有进入本仓库协助阅读、整理或巡检的 AI Agent 请严格遵守以下规范。"
            sec_rules = (
                "- **仅存放**与公司业务无关的通用内容：通用工程经验、开源技术、AI 原理、生活常识、工具链心得与个人读书笔记。\n"
                "- **严禁写入或提交**任何公司内部信息：公司/项目内部名、内部服务/仓库名、真实库表名或 DDL、内部配置 Key、内部单号/MR 号、内部域名或链接、密钥/Token/密码、个人隐私数据（PII）。\n"
                "- `git commit` / `git push` 前必须运行 `lint_vault.py --check-sensitive --strict` 并审阅 `git diff`，确认无敏感信息与断链。"
            )
            cat_note = f"本库允许的 `category` 枚举：{cat_str}（`work` / `ops` 仅限工作库，严禁放入本库）。"
            sync_step = "跑完脱敏与断链核查后再提交推送，并用简洁中文汇报变更清单与待确认项。"

        return f"""{title}

{intro}

## 1. 安全边界（硬规则）

{sec_rules}

## 2. 目录结构、分类与生命周期

| 目录 / 文件 | 用途 | 规范 |
| --- | --- | --- |
| `inbox/` | 临时随手记、链接、碎片想法 | 不必强求格式；定期整理归档后清空已处理项 |
| `raw/` | 不可变原始资料归档（长文剪藏、论文摘录、会议逐字稿、核心方案/故障快照） | **只增不改**；命名 `YYYY-MM-DD-<slug>.md`，frontmatter 含 `title`/`date`/`source_type`/`source_url`/`status`（`raw`\\|`compiled`）/`compiled_to`（详见 `raw/README.md`）；短平快结论不必强塞 `raw/` |
| `notes/` | 已整理的单篇笔记 | **平铺存放**，一主题一文件，小写连字符英文文件名；必填 frontmatter：`title`/`date`/`category`/`tags`/`project`/`status`；提炼自 `raw/` 或外部材料时须带 `sources` |
| `topics/` | 跨多篇笔记提炼的专题总览（MOC） | 同一领域积累 3 篇以上笔记时建专题索引 |
| `archive/` | 已过期或不再维护的历史笔记 | 过期条目移出主索引放入 `archive/`，避免新旧结论打架 |
| `index.md` | 知识库总目录索引 | 按 `category` 分组展示；每次增删改笔记或原始资料必须同步更新 `index.md` 与更新时间 |

{cat_note}

## 3. 读取与溯源防幻觉规则（先索引、后检索、按需读）

1. **禁止一次全量读取所有笔记**：回答问题或整理前，先读 `index.md` 和相关 `topics/`，或用 `rg` 按关键词/标签定位，再只打开命中的 1~2 篇 `notes/`（需要核验原话时再按 `sources` 回查 `raw/`）。
2. **区分事实、推断与待确认**：从 `raw/` 或外部材料提炼进 `notes/` 时，须在 frontmatter 写入 `sources` 留痕来源；Agent 的延伸推断显式标注 `【推断】`，未核实细节显式标注 `【待确认】`；新结论推翻旧结论时，直接更新原笔记或标注废弃。
3. **原始资料只增不改**：`raw/` 正文原文不可被 Agent 改写或润色，仅在提炼完成后更新 frontmatter 的 `status: compiled` 与 `compiled_to`。
4. **只保存可复用干货**：`notes/` 沉淀原则、结论、方案对比、排查步骤与踩坑，不把整段聊天流水账搬进笔记。

## 4. 整理与定期巡检流程

1. 扫描 `inbox/`，将明确可归类的碎片提炼写入 `notes/` 并清空已处理项；有歧义的先列清单请用户确认。
2. 扫描 `raw/`，列出尚未提炼（`status: raw`）的原始资料，并核对 `raw/` 的 `compiled_to` 与 `notes/` 的 `sources` 是否互相有效、无断链。
3. 检查重复/重叠笔记、过时结论、失效内部链接与 `index.md` 遗漏。
4. {sync_step}
"""

    # English version
    if vault_type == "work":
        title = "# AGENTS.md — Work Knowledge Base Protocol (Local-First / Air-Gapped)"
        intro = "This is a local-first, company-internal Work Knowledge Base. Every AI agent reading, compiling, or auditing this vault must follow these rules."
        sec_rules = (
            "- **Never connect or push this vault to external personal GitHub / public Git hosts** (`external_git_allowed: false` in `.exo-brain.json`). Mirror only to company-approved intranet tools (e.g., personal Feishu/Lark space, Confluence, internal GitLab).\n"
            "- Never store secrets, tokens, passwords, credentials, or real user PII.\n"
            "- Route non-company general knowledge (life, reading, open-source concepts) exclusively to your separate Personal Vault."
        )
        cat_note = f"Allowed `category` values in this vault: {cat_str} (`life` / `reading` / `other` belong in the Personal Vault)."
        sync_step = "If an intranet wiki mirror is configured, reconcile local-vs-remote drift (never push to external personal GitHub)."
    else:
        title = "# AGENTS.md — Personal Knowledge Base Protocol"
        intro = "This is a personal, strictly non-company general knowledge base. Every AI agent reading, compiling, or auditing this vault must follow these rules."
        sec_rules = (
            "- **Store only non-company general knowledge**: software engineering, open-source tools, AI fundamentals, reading notes, and life/productivity knowledge.\n"
            "- **Never write or commit company-internal data**: employer/project codenames, internal service/repo names, real DB schemas/DDLs, internal config keys, ticket/MR IDs, internal URLs/domains, secrets/tokens, or sensitive PII.\n"
            "- Before `git commit` / `git push`, run `lint_vault.py --check-sensitive --strict` and inspect `git diff` to verify zero leaks or broken links."
        )
        cat_note = f"Allowed `category` values in this vault: {cat_str} (`work` / `ops` are strictly forbidden here)."
        sync_step = "Run sanitization and link checks before committing/pushing, then summarize changes concisely."

    return f"""{title}

{intro}

## 1. Security Boundaries (Hard Rules)

{sec_rules}

## 2. Directory Layout, Categories & Lifecycle

| Path | Purpose | Convention |
| --- | --- | --- |
| `inbox/` | Ephemeral quick capture (thoughts, links, fragments) | Free-form; clear items after triaging into `notes/` |
| `raw/` | Immutable source archive (articles, papers, transcripts, snapshots) | **Append-only**; `YYYY-MM-DD-<slug>.md` with frontmatter `title`, `date`, `source_type`, `source_url`, `status` (`raw`\\|`compiled`), `compiled_to` (see `raw/README.md`) |
| `notes/` | Synthesized single-topic notes | **Flat directory**, kebab-case filenames; required YAML frontmatter: `title`, `date`, `category`, `tags`, `project`, `status`; add `sources` when compiled from `raw/` or external references |
| `topics/` | Cross-note synthesis / Maps of Content (MOC) | Create once a topic accumulates 3+ related notes |
| `archive/` | Retired or superseded historical notes | Move stale notes out of `index.md` into `archive/` to prevent contradictions |
| `index.md` | Master table of contents | Group `notes/` by `category`; update on every add/remove/rename |

{cat_note}

## 3. Progressive Reading & Anti-Hallucination Rules

1. **Never bulk-read the entire vault**: Read `index.md` and relevant `topics/` first, or locate files with `rg`, then open only the 1–2 relevant `notes/` (follow `sources` into `raw/` only when exact wording must be verified).
2. **Separate facts, inferences, and unknowns**: Record provenance in `sources`; mark extrapolations `[Inferred]` and unverified details `[TBD]`. When new facts supersede old ones, update the note or mark it `status: deprecated`.
3. **Immutable `raw/` bodies**: Never rewrite or summarize over `raw/` body text — only update frontmatter `status` and `compiled_to`.
4. **High-signal notes only**: Capture reusable conclusions, trade-offs, runbooks, and pitfalls rather than raw chat transcripts.

## 4. Triage & Weekly Review Workflow

1. Triage `inbox/` into `notes/` and clear processed entries; ask the owner about ambiguous items.
2. Audit `raw/` for uncompiled entries (`status: raw`) and verify bidirectional provenance (`compiled_to` <-> `sources`).
3. Check for duplicates, stale/contradictory claims, broken internal links, and `index.md` omissions.
4. {sync_step}
"""


def render_vault_readme(vault_type: str, lang: str, categories: List[str]) -> str:
    cat_str = " / ".join(f"`{c}`" for c in categories)
    if lang == "zh":
        heading = "# 工作知识库（Work KB）" if vault_type == "work" else "# 个人通用知识库（Personal Notes）"
        summary = (
            "本地优先的公司工作知识库（兼容 Obsidian / VS Code），严格与个人外部 GitHub 隔离。"
            if vault_type == "work"
            else "纯个人、与公司业务完全无关的通用知识库（兼容 Obsidian / VS Code），经脱敏检查后同步个人 Git。"
        )
        return f"""{heading}

{summary}

## 目录结构

- `inbox/`：临时随手记的零散想法、链接（处理完清空）
- `raw/`：不可变原始资料归档（只增不改，供 `notes/` 溯源；详见 [raw/README.md](raw/README.md)）
- `notes/`：已整理的单篇笔记（平铺存放，通过 frontmatter `category` 分类：{cat_str}）
- `topics/`：跨多篇笔记提炼的专题总结 / MOC
- `archive/`：归档/已废弃的历史笔记
- `index.md`：总目录索引（按 `category` 分组）

协作与安全规范见 [AGENTS.md](AGENTS.md)。
"""

    heading = "# Work Knowledge Base" if vault_type == "work" else "# Personal Knowledge Base"
    summary = (
        "Local-first company work knowledge base (Obsidian-compatible), strictly air-gapped from external personal GitHub."
        if vault_type == "work"
        else "Local-first personal general knowledge base (Obsidian-compatible), synced to personal Git after sanitization checks."
    )
    return f"""{heading}

{summary}

## Directory Structure

- `inbox/`: Ephemeral quick capture (clear after triaging)
- `raw/`: Immutable source archive (append-only; see [raw/README.md](raw/README.md))
- `notes/`: Flat synthesized notes categorized via frontmatter `category` ({cat_str})
- `topics/`: Cross-note synthesis / Maps of Content (MOC)
- `archive/`: Retired historical notes
- `index.md`: Master index grouped by `category`

See [AGENTS.md](AGENTS.md) for agent collaboration and security rules.
"""


def render_index_md(vault_type: str, lang: str, categories: List[str]) -> str:
    cat_str = " / ".join(f"`{c}`" for c in categories)
    date_str = today_str()
    if lang == "zh":
        title = "# 工作知识库总索引" if vault_type == "work" else "# 个人通用知识库总索引"
        return f"""{title}

> 更新时间：{date_str}

## 专题（topics）

（暂无）

## 笔记（notes）

> `notes/` 保持平铺，按 frontmatter `category` 分组：{cat_str}。仅展示已有笔记的分类。

（暂无）

## 原始资料（raw）

> 不可变原文归档，只增不改，通过 frontmatter `status: raw | compiled` 与 `compiled_to` 追踪提炼进度；详见 [raw/README.md](raw/README.md)。

（暂无）

## 待整理（inbox）

（暂无）
"""

    title = "# Work Knowledge Base Index" if vault_type == "work" else "# Personal Knowledge Base Index"
    return f"""{title}

> Updated: {date_str}

## Topics (MOC)

(None yet)

## Notes

> Keep `notes/` flat and grouped by frontmatter `category`: {cat_str}. Render only categories that have notes.

(None yet)

## Raw Sources (`raw/`)

> Immutable original source archive (append-only). Track synthesis via frontmatter `status: raw | compiled` and `compiled_to`; see [raw/README.md](raw/README.md).

(None yet)

## Inbox

(Empty)
"""


def render_gitignore() -> str:
    return """.DS_Store
Thumbs.db
.obsidian/workspace.json
.obsidian/workspace-mobile.json
.trash/
"""


def write_if_needed(path: Path, content: str, force: bool) -> str:
    if path.exists() and not force:
        return "skipped"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return "written"


def init_single_vault(
    root: Path,
    vault_type: str,
    lang: str,
    categories: List[str],
    force: bool,
) -> Dict[str, object]:
    root = root.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)

    dirs = ["inbox", "raw", "notes", "topics", "archive"]
    for d in dirs:
        (root / d).mkdir(parents=True, exist_ok=True)

    config = {
        "schema_version": 1,
        "vault_type": vault_type,
        "language": lang,
        "external_git_allowed": vault_type == "personal",
        "max_raw_binary_mb": 5 if vault_type == "personal" else 20,
        "allowed_categories": categories,
        "forbidden_patterns": [],
    }

    files: List[Tuple[Path, str]] = [
        (root / ".exo-brain.json", json.dumps(config, indent=2, ensure_ascii=False) + "\n"),
        (root / ".gitignore", render_gitignore()),
        (root / "AGENTS.md", render_agents_md(vault_type, lang, categories)),
        (root / "CLAUDE.md", "Follow `AGENTS.md` in this repository root.\n"),
        (root / "README.md", render_vault_readme(vault_type, lang, categories)),
        (root / "index.md", render_index_md(vault_type, lang, categories)),
        (root / "raw" / "README.md", render_raw_readme(vault_type, lang)),
        (root / "inbox" / ".gitkeep", ""),
        (root / "notes" / ".gitkeep", ""),
        (root / "topics" / ".gitkeep", ""),
        (root / "archive" / ".gitkeep", ""),
    ]

    created: List[str] = []
    skipped: List[str] = []
    for fpath, content in files:
        status = write_if_needed(fpath, content, force=force)
        rel = str(fpath.relative_to(root))
        if status == "written":
            created.append(rel)
        else:
            skipped.append(rel)

    return {
        "vault_type": vault_type,
        "path": str(root),
        "language": lang,
        "allowed_categories": categories,
        "external_git_allowed": config["external_git_allowed"],
        "created": created,
        "skipped": skipped,
    }


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Initialize exo-brain local-first knowledge base vaults (personal, work, or dual)."
    )
    parser.add_argument(
        "--mode",
        choices=["dual", "personal", "work"],
        default="dual",
        help="Vault mode to initialize (default: dual).",
    )
    parser.add_argument(
        "--personal-dir",
        default="~/personal-notes",
        help="Path for the Personal Vault (default: ~/personal-notes).",
    )
    parser.add_argument(
        "--work-dir",
        default="~/work-kb",
        help="Path for the Work Vault (default: ~/work-kb).",
    )
    parser.add_argument(
        "--lang",
        choices=["en", "zh"],
        default="en",
        help="Template language for generated Markdown files (default: en).",
    )
    parser.add_argument(
        "--categories",
        default="",
        help="Optional comma-separated custom category list (applies to single-vault mode).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing scaffold files.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON summary.",
    )
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    custom_cats = [c.strip() for c in args.categories.split(",") if c.strip()] if args.categories else []

    targets: List[Tuple[str, Path, List[str]]] = []
    if args.mode in ("work", "dual"):
        cats = custom_cats if (custom_cats and args.mode == "work") else list(DEFAULT_CATEGORIES["work"])
        targets.append(("work", Path(args.work_dir), cats))
    if args.mode in ("personal", "dual"):
        cats = custom_cats if (custom_cats and args.mode == "personal") else list(DEFAULT_CATEGORIES["personal"])
        targets.append(("personal", Path(args.personal_dir), cats))

    if len(targets) == 2 and targets[0][1].expanduser().resolve() == targets[1][1].expanduser().resolve():
        print("Error: --work-dir and --personal-dir must be physically separate directories.", file=sys.stderr)
        return 2

    results = [
        init_single_vault(path, vtype, args.lang, cats, force=args.force)
        for vtype, path, cats in targets
    ]

    if args.json:
        print(json.dumps({"ok": True, "vaults": results}, indent=2, ensure_ascii=False))
    else:
        for res in results:
            print(f"[{res['vault_type'].upper()}] {res['path']}")
            print(f"  created: {len(res['created'])} files, skipped: {len(res['skipped'])} files")
            print(f"  categories: {', '.join(res['allowed_categories'])}")
            if res["vault_type"] == "personal":
                print("  tip: add company names / internal domains to .exo-brain.json -> forbidden_patterns")
            else:
                print("  security: external_git_allowed=false (never push this vault to external personal GitHub)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
