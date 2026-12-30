---
name: exo-brain
description: >
  Builds, curates, and audits a local-first dual knowledge base (physically isolated Work KB and
  Git-synced Personal KB) using a 4-layer LLM Wiki architecture (inbox, immutable raw sources,
  flat categorized notes with provenance, and MOC topics). Use when setting up or organizing a
  personal/work knowledge base, routing notes between company-internal and personal vaults,
  archiving articles/papers/transcripts into raw/, compiling structured notes with source links,
  sanitizing notes before pushing to GitHub, or running scheduled weekly KB lint/reviews.
  适用场景：搭建或维护个人与公司双库隔离的知识库、沉淀笔记与原始资料、双库路由与脱敏检查、定期知识库巡检。
---

# exo-brain — Dual-Vault Local-First LLM Wiki Skill

Maintain a compounding, Obsidian-compatible Markdown knowledge base with **strict physical isolation between company-internal and personal knowledge**, an **immutable `raw/` source layer** for provenance, and **deterministic zero-dependency linting**.

## When NOT to Use

- Do not use for editing application source code or running software CI/deployments.
- Do not use as a substitute for large-scale enterprise vector RAG platforms (10k+ rapidly mutating docs).
- Never bypass the physical boundary between Work and Personal vaults or commit secrets/company data into external Git repositories.

---

## Core Architecture

### 1. Dual-Vault Physical Isolation

| Vault | Scope | Storage & Sync | External GitHub |
| :--- | :--- | :--- | :--- |
| **Work Vault** | Company business designs, internal architecture, incident postmortems, ops runbooks | Local Markdown + optional intranet wiki mirror (Feishu/Lark, Confluence, Notion, internal Git) | **Strictly forbidden** |
| **Personal Vault** | General engineering, AI concepts, open-source tooling, reading notes, life/productivity | Local Markdown synced to personal Git repo (after sanitization gate) | Allowed (private or public) |

**Routing rule**:
- Contains company/internal identifiers, proprietary designs, internal URLs, schemas, or workplace processes → **Work Vault only**.
- Strictly general, non-company knowledge → **Personal Vault only** (do not dual-write personal life/reading notes into a company wiki).

### 2. Four-Layer LLM Wiki Structure

Every vault follows the same predictable directory layout:

```text
<vault>/
├── AGENTS.md        # Contract read by any AI agent (Claude Code, Codex, Cursor, Orca, etc.)
├── CLAUDE.md        # Pointer: "Follow AGENTS.md in this repository root."
├── .exo-brain.json  # Vault type (work|personal), allowed categories, forbidden leak patterns
├── index.md         # Master Map of Content grouped by category + raw/ & inbox/ status
├── inbox/           # Ephemeral quick capture (thoughts, URLs, fragments) — clear after triage
├── raw/             # Immutable source archive (articles, papers, transcripts, snapshots) — append-only
├── notes/           # Flat synthesized notes with YAML frontmatter (category + sources)
├── topics/          # Cross-note synthesis / Maps of Content (create when a topic has 3+ notes)
└── archive/         # Retired/superseded notes moved out of active index
```

**Unified `category` enum** (keep `notes/` flat; group `index.md` by `category`):
- Work-only categories: `work`, `ops` (forbidden inside a `personal` vault)
- Shared categories (routed by confidentiality): `tech`, `ai`
- Personal-only categories: `life`, `reading`, `other`

---

## Operational Workflows

### Workflow 1: Bootstrap a New Vault (or Dual-Vault Pair)

Run the bundled zero-dependency initializer:

```bash
# Dual-vault setup (recommended for engineers separating work & personal notes)
python3 scripts/init_vault.py \
  --mode dual \
  --work-dir ~/work-kb \
  --personal-dir ~/personal-notes \
  --lang en   # or --lang zh

# Single vault setup
python3 scripts/init_vault.py --mode personal --personal-dir ~/personal-notes --lang en
```

- Safe to re-run: existing files are preserved unless `--force` is passed.
- Immediately customize `forbidden_patterns` in the Personal Vault's `.exo-brain.json` with your employer's name, internal domains, and ticket prefixes so the linter blocks accidental leaks.

### Workflow 2: Capture & Ingest (`inbox/` vs `raw/`)

Decide where incoming material belongs before writing:

- **Short thoughts, quick links, unverified snippets** → `inbox/` (ephemeral; clear once processed into `notes/`).
- **Long-form sources worth re-verifying later** (articles, papers, meeting transcripts, key design/incident snapshots, book excerpts) → `raw/YYYY-MM-DD-<short-slug>.md`.
- **Short, self-contained takeaways from conversation** → write directly to `notes/` without forcing a `raw/` copy.

Rules for `raw/` files (see `references/schema-and-provenance.md` for full template):
1. Include YAML frontmatter: `title`, `date`, `source_type`, `source_url`, `status: raw`, `compiled_to: []`.
2. **Immutability**: Once saved, **never rewrite or polish the body** of a `raw/` file. Only frontmatter `status` (`raw` → `compiled`) and `compiled_to` may be updated after synthesis.
3. For Git-synced Personal Vaults, keep binaries under `max_raw_binary_mb` (default 5 MB); prefer Markdown/text clippings or excerpts + `source_url`.

### Workflow 3: Progressive Read & Compile into `notes/`

**Progressive reading protocol (prevent context bloat)**:
1. Never bulk-read every note in `notes/`.
2. Read `index.md` and relevant `topics/` first, or locate candidates with `rg` by keyword/tag.
3. Open only the 1–2 matching `notes/` files; follow `sources` into `raw/` only when exact wording or verification is required.

**Compilation & provenance protocol**:
1. Create or update a flat file in `notes/<kebab-case-slug>.md` with required YAML frontmatter (`title`, `date`, `category`, `tags`, `project`, `status`, plus `sources` when derived from `raw/` or external material).
2. Keep prose concise and scannable: lead with conclusions, trade-offs, tables, and diagrams; avoid dumping raw chat transcripts.
3. **Anti-hallucination markers**:
   - Cite verified sources via `sources` (frontmatter) and inline references.
   - Explicitly label agent extrapolations as `[Inferred]` (or `【推断】`).
   - Explicitly label unverified facts as `[TBD]` (or `【待确认】`).
   - When new findings supersede old ones, update the existing note or mark it deprecated with a link to the replacement.
4. Update the corresponding `raw/` file's frontmatter (`status: compiled`, append the note path to `compiled_to`).
5. Update `index.md` (grouped under the note's `category`) and its last-updated date. When a topic accumulates 3+ notes, synthesize a MOC in `topics/`.

### Workflow 4: Sanitization Gate & Sync

- **Personal Vault (Git-synced)**:
  1. Run `python3 scripts/lint_vault.py --vault <personal-dir> --check-sensitive --strict`.
  2. Review `git diff` to confirm zero company identifiers, secrets, tokens, or PII.
  3. Commit and push only when checks pass cleanly.
- **Work Vault (Local-only / Optional Intranet Mirror)**:
  1. Never configure an external personal GitHub/GitLab remote (`lint_vault.py` flags this as a critical error).
  2. If mirroring to a company-managed wiki (Feishu/Lark, Confluence, Notion, or internal GitLab), follow `references/enterprise-mirror-guide.md` to sync changes and update the mirror root index.

### Workflow 5: Scheduled Weekly Lint & Review

Run deterministic validation first, then perform semantic review:

```bash
python3 scripts/lint_vault.py --vault ~/work-kb --vault ~/personal-notes --format markdown
```

Then review and report concisely:
1. **Backlog**: Triage `inbox/` items and list uncompiled `raw/` items (`status: raw`); archive unambiguous items or ask the owner when ambiguous.
2. **Integrity**: Fix broken internal links, `raw/compiled_to ↔ notes/sources` mismatches, missing `category`/frontmatter, and orphan files missing from `index.md`.
3. **Knowledge Hygiene**: Flag duplicate/overlapping notes, stale or contradictory claims, oversized notes needing splits, and local-vs-mirror drift.
4. **Silent-when-clean**: If nothing needs action, output a brief 1–2 line healthy confirmation.

See `references/weekly-review-prompt.md` for copy-paste automation prompts (Orca, cron, Claude Code, Codex).

---

## Reference Docs (Load On Demand)

- `references/schema-and-provenance.md` — Exact YAML frontmatter templates (`raw/`, `notes/`, `topics/`), `.exo-brain.json` configuration, and anti-hallucination guidelines.
- `references/enterprise-mirror-guide.md` — Patterns for syncing a local Work Vault with company-managed wikis (Feishu/Lark, Confluence, Notion, internal GitLab) without breaking air-gap isolation.
- `references/weekly-review-prompt.md` — Ready-to-use scheduled review prompts in English and Chinese.
