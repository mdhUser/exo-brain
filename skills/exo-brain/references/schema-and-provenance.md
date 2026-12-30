# Schema, Provenance & Anti-Hallucination Reference

## 1. `.exo-brain.json` Vault Manifest

Created automatically by `scripts/init_vault.py` at each vault root. Used by `scripts/lint_vault.py` to enforce vault-specific policies.

```json
{
  "schema_version": 1,
  "vault_type": "personal",
  "language": "en",
  "external_git_allowed": true,
  "max_raw_binary_mb": 5,
  "allowed_categories": ["tech", "ai", "life", "reading", "other"],
  "forbidden_patterns": [
    "acme-internal\\.example\\.com",
    "INTERNAL-TICKET-[0-9]+"
  ]
}
```

Key fields:
- `vault_type`: `"work"` or `"personal"`.
- `external_git_allowed`: Set to `false` for `"work"` vaults so `lint_vault.py` raises a **critical error** if a public/external Git remote (`github.com`, `gitlab.com`, `bitbucket.org`, `gitee.com`) is detected.
- `allowed_categories`: Prevents accidental cross-vault pollution (e.g., `work`/`ops` notes inside a `personal` vault).
- `forbidden_patterns`: List of case-insensitive regex patterns blocked by `--check-sensitive` (always enabled for `personal` vaults). Populate this with your employer name, internal domains, service prefixes, and ticket formats.
- `max_raw_binary_mb`: Maximum size in MiB for non-text files in a Git-synced vault (default `5`).

---

## 2. `raw/` Frontmatter Template

File path: `raw/YYYY-MM-DD-<short-kebab-slug>.md`

```yaml
---
title: Original Source Title
date: 2026-12-30
source_type: article    # article | paper | meeting | doc | incident | podcast | video | book | thread
source_url: "https://example.com/article"
author: "Author Name"   # optional
status: raw             # raw (uncompiled) | compiled (synthesized into notes/)
compiled_to: []         # relative paths, e.g. ["notes/my-synthesized-note.md"]
---
```

### Immutability Contract
- Once captured, **the Markdown body of a `raw/` file is strictly read-only**.
- Agents must never summarize over, paraphrase, or delete paragraphs inside `raw/`.
- Only `status` (`raw` → `compiled`) and `compiled_to` may be updated after synthesizing into `notes/`.
- If updated source material arrives later, save a new dated file in `raw/` rather than overwriting history.

---

## 3. `notes/` Frontmatter Template

File path: `notes/<kebab-case-slug>.md` (keep `notes/` flat — no nested topic subdirectories).

```yaml
---
title: Concise Topic Title
date: 2026-12-30
category: tech          # must be in vault's allowed_categories
tags:
  - architecture
  - knowledge-base
project: general        # optional project or domain label
status: verified        # active | verified | draft | deprecated
sources:                # required when compiled from raw/ or external references
  - raw/2026-12-30-source-slug.md
  - https://example.com/reference
---
```

### Bidirectional Provenance Contract
- Every local `raw/...` entry listed in a note's `sources` must exist on disk, and that `raw/` file should list the note in `compiled_to` with `status: compiled`.
- Every path listed in a `raw/` file's `compiled_to` must exist on disk, and that note should reference the `raw/` file in `sources`.
- `scripts/lint_vault.py` verifies both directions automatically.

---

## 4. `topics/` (Map of Content) Template

Create a MOC in `topics/<domain-slug>.md` once a domain accumulates **3 or more related notes**.

```yaml
---
title: Domain Architecture Overview (MOC)
date: 2026-12-30
status: active
---

# Domain Architecture Overview (MOC)

Brief 2–3 sentence synthesis explaining how the notes below connect and what mental model ties them together.

## Core Notes

- [Note A](../notes/note-a.md) — Key takeaway
- [Note B](../notes/note-b.md) — Key takeaway

## Open Questions / Watchlist

- [TBD] Unresolved cross-note question
```

---

## 5. Anti-Hallucination & Epistemic Hygiene

| Marker (EN / ZH) | Meaning | When to Use |
| :--- | :--- | :--- |
| Citation / `sources` | Verified fact grounded in a source | Direct quotes, measurements, specs, merged PRs, verified runbooks |
| `[Inferred]` / `【推断】` | Logical extrapolation by human or agent | Cause-effect hypotheses, architectural recommendations not explicitly stated in the source |
| `[TBD]` / `【待确认】` | Unverified detail or open question | Missing confirmation, ambiguous behavior, pending stakeholder decision |
| `status: deprecated` | Superseded knowledge | Old design/rule replaced by a newer conclusion (link directly to replacement) |

---

## 6. Scaling Strategy (Don't Over-Engineer Early)

| Vault Size | Recommended Retrieval & Structure |
| :--- | :--- |
| **1 – 50 notes** | `index.md` + `rg` keyword search + `raw/` provenance + weekly lint. Zero vector DB needed. |
| **50 – 150 notes** | Evolve recurring project retros into evergreen entity/system notes linked with `[[wikilinks]]`; add contradiction checks to weekly reviews. |
| **150+ notes** | Layer on an **on-device local hybrid search engine** (e.g., `qmd` via SQLite FTS5 + local embeddings + local reranker over MCP) so semantic search stays 100% offline with zero cloud leakage and zero changes to your Markdown files. |
