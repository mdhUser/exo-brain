# exo-brain

> **Local-first Dual-Vault LLM Wiki Skill** — physically isolated **Work KB** + Git-synced **Personal KB**, 4-layer compounding Markdown (`inbox` → `raw` → `notes` → `topics`), bidirectional source provenance, and deterministic zero-dependency linting.

**English** | [中文](README_zh.md)

[![CI](https://github.com/mdhUser/exo-brain/actions/workflows/ci.yml/badge.svg)](https://github.com/mdhUser/exo-brain/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

---

## Why `exo-brain`?

Most open-source AI knowledge base setups either:
1. Over-engineer early with heavy vector databases and cloud RAG pipelines (high maintenance, chunk-boundary amnesia, and company data privacy risks), or
2. Assume a single Obsidian + GitHub vault — ignoring the everyday reality of engineers who need **company knowledge** and **personal knowledge** to compound separately without ever leaking work data to personal GitHub.

`exo-brain` packages a battle-tested **Agent Skill + zero-dependency Python toolchain** built around the **LLM Wiki** paradigm (compile knowledge upfront into structured local Markdown rather than re-stitching raw chunks on every query):

- **Physical Dual-Vault Isolation**: Separate **Work Vault** (local-only + optional intranet wiki mirror, hard-blocked from external public Git remotes) and **Personal Vault** (strictly non-company, Git-synced with automated pre-push secret & keyword sanitization).
- **4-Layer Compounding Layout**: `inbox/` (ephemeral) → `raw/` (immutable source archive) → `notes/` (flat, categorized synthesis) → `topics/` (MOC overviews) + `index.md`.
- **Bidirectional Provenance & Anti-Hallucination**: Read-only `raw/` bodies track `status: raw | compiled` and `compiled_to`; `notes/` link back via `sources`; agent extrapolations are explicitly marked `[Inferred]` and unverified details `[TBD]`.
- **Progressive Reading**: Agents read `index.md` / `topics/` or `rg` first and open only 1–2 relevant notes instead of flooding the context window.
- **Zero-Dependency Linter**: Pure Python 3.9+ scripts validate frontmatter schemas, category boundaries, `raw ↔ notes` bidirectional links, broken relative links, `index.md` coverage, binary file limits, Work Vault Git air-gap, and secret/custom-pattern leaks.
- **Cross-Agent Compatible**: Works out of the box with **Claude Code**, **Cursor**, **Codex**, **Antigravity**, **Orca**, and **OpenCode** (Obsidian-friendly plain Markdown).

---

## Architecture

```mermaid
flowchart LR
    Input["Incoming Material<br/>(Articles, Transcripts, Notes, Incidents)"] --> Router{"Confidentiality<br/>Router"}

    Router -->|"Company / Internal"| Work["Work Vault (Local-Only)<br/>external_git_allowed: false"]
    Router -->|"General / Personal"| Personal["Personal Vault (Local + Git)<br/>Sanitization Gate Enabled"]

    Work -.->|"Optional Intranet Mirror<br/>(Feishu/Lark, Confluence, Internal Git)"| Mirror["Intranet Wiki"]
    Personal -->|"lint_vault --check-sensitive"| GitHub["Personal GitHub"]

    subgraph Vault["4-Layer LLM Wiki (Inside Each Vault)"]
        Inbox["inbox/<br/>Ephemeral capture"] --> Notes["notes/<br/>Flat + YAML category + sources"]
        Raw["raw/<br/>Immutable sources (append-only)"] -->|"Compile (read-only body)"| Notes
        Notes -->|"Bidirectional provenance"| Raw
        Notes -->|"3+ related notes"| Topics["topics/<br/>Maps of Content (MOC)"]
        Notes --> Index["index.md<br/>Grouped by category"]
        Topics --> Index
    end
```

### Layer Reference

| Path | Role | Mutability | Typical Content |
| :--- | :--- | :--- | :--- |
| `inbox/` | Ephemeral inbox | Clear after triage | Quick thoughts, links, unverified snippets |
| `raw/` | Original source archive | **Append-only (read-only body)** | Articles, papers, meeting transcripts, design/incident snapshots |
| `notes/` | Synthesized knowledge | Living notes (flat dir + `category`) | Architecture decisions, runbooks, pitfalls, distilled takeaways |
| `topics/` | Maps of Content (MOC) | Living overviews | Cross-note synthesis created once a domain reaches 3+ notes |
| `archive/` | Retired history | Cold storage | Superseded or deprecated notes removed from `index.md` |
| `index.md` | Master index | Updated on every change | Category-grouped directory read first by agents |

---

## Quick Start

### 1. Install the Skill

**Via `npx skills` (recommended):**
```bash
npx skills add mdhUser/exo-brain -g
```

**Or clone and install locally:**
```bash
git clone https://github.com/mdhUser/exo-brain.git
cd exo-brain
./install.sh
```

### 2. Initialize Your Vaults

Create a physically isolated **Dual-Vault** pair (supports `--lang en` or `--lang zh`):

```bash
python3 ~/.agents/skills/exo-brain/scripts/init_vault.py \
  --mode dual \
  --work-dir ~/work-kb \
  --personal-dir ~/personal-notes \
  --lang en
```

Or initialize a single vault (`--mode personal` or `--mode work`). Re-running is safe — existing files are skipped unless `--force` is passed.

### 3. Configure Your Sanitization Guardrails

Open `~/personal-notes/.exo-brain.json` and add regex patterns for your employer name, internal domains, service prefixes, or ticket IDs:

```json
{
  "forbidden_patterns": [
    "my-company-name",
    "internal\\.corp\\.example",
    "CORP-\\d+"
  ]
}
```

### 4. Run Deterministic Lint & Sanitization

```bash
# Audit both vaults (Markdown report)
python3 ~/.agents/skills/exo-brain/scripts/lint_vault.py \
  --vault ~/work-kb \
  --vault ~/personal-notes

# Strict pre-push gate for Personal Vault (fails with exit code 1 on any error or leak)
python3 ~/.agents/skills/exo-brain/scripts/lint_vault.py \
  --vault ~/personal-notes \
  --check-sensitive \
  --strict
```

### 5. Use Naturally with Your AI Agent

Once installed, simply tell your agent:
- *"Save this article into `raw/` and compile a note with provenance links."*
- *"Triage my `inbox/` and route work vs personal notes properly."*
- *"Run our weekly KB review and fix broken links or unindexed notes."*
- *"Sanitize my personal notes and check if they are safe to push to GitHub."*

---

## What `lint_vault.py` Checks

| Check | Severity | Purpose |
| :--- | :--- | :--- |
| Vault structure (`inbox/`, `raw/`, `notes/`, `topics/`, `index.md`, `AGENTS.md`) | Error | Ensures consistent LLM Wiki layout |
| Work Vault external Git remote guard (`github.com`, `gitlab.com`, `bitbucket.org`, `gitee.com`) | **Error** | Prevents accidentally pushing company notes to public/personal Git hosts |
| `notes/` YAML frontmatter & `allowed_categories` | Error | Blocks `work`/`ops` notes from entering a `personal` vault |
| `notes/` flat directory hygiene | Warning | Keeps `notes/` flat; relies on frontmatter `category` + `index.md` |
| `raw/` schema + bidirectional `compiled_to ↔ sources` | Error / Warning | Guarantees unbroken source provenance without editing `raw/` bodies |
| Broken relative Markdown links (code-block aware) | Error | Prevents stale internal references |
| `index.md` coverage | Warning | Surfaces orphan notes/topics missing from the master index |
| Binary file size limit (default 5 MB for Personal Vault) | Error / Warning | Keeps Git repos fast and clean |
| Secret tokens (AWS, GitHub, OpenAI/Anthropic, Slack, private keys) + custom `forbidden_patterns` | **Error** | Pre-push leak prevention (redacts matched values in output) |
| `inbox/` & uncompiled `raw/` (`status: raw`) backlog | Info | Surfaces pending items during weekly reviews |

---

## Scaling Philosophy (No Premature RAG)

| Vault Size | Recommended Approach |
| :--- | :--- |
| **1 – 50 notes** | `index.md` + `rg` + `raw/` provenance + weekly lint. Higher precision and zero infra overhead. |
| **50 – 150 notes** | Graduate recurring project retros into evergreen entity/system notes linked with `[[wikilinks]]`; audit contradictions weekly. |
| **150+ notes** | Layer on an offline local hybrid search tool (such as [`qmd`](https://github.com/tobi/qmd) with SQLite FTS5 + local embeddings + MCP) — zero cloud uploads, zero changes to your Markdown files. |

---

## Repository Structure

```text
exo-brain/
├── README.md                                  # English documentation
├── README_zh.md                               # Chinese documentation
├── install.sh                                 # Local installer (~/.agents/skills + ~/.claude/skills)
├── LICENSE                                    # MIT License
├── .github/workflows/ci.yml                   # Unit tests, SKILL.md validation, CLI smoke tests
├── skills/exo-brain/
│   ├── SKILL.md                               # Agent Skill instructions (progressive disclosure)
│   ├── scripts/
│   │   ├── init_vault.py                      # Dual/single vault scaffolder (stdlib only)
│   │   └── lint_vault.py                      # Linter, provenance auditor & leak scanner (stdlib only)
│   └── references/
│       ├── schema-and-provenance.md           # Frontmatter templates & anti-hallucination markers
│       ├── enterprise-mirror-guide.md         # Optional intranet wiki mirroring (Feishu/Lark, Confluence, etc.)
│       └── weekly-review-prompt.md            # Scheduled review prompts (EN & ZH)
└── tests/
    └── test_exo_brain.py                      # Unit test suite
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
