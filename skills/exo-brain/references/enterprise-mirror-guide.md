# Enterprise Wiki Mirror Guide (Work Vault)

The **Work Vault** stays local-first in plain Markdown so AI coding/knowledge agents can read, search (`rg`), and lint it in milliseconds. However, engineers often need mobile access, browser search, or team-safe cloud backup inside their company's approved workspace.

This guide shows how to pair a local Work Vault with an **intranet-approved mirror** while preserving strict isolation from external personal services.

---

## Core Security Invariant

1. **Local Work Vault is the source of truth** for AI agents (fast filesystem navigation, zero API rate limits, instant diffs).
2. **Never attach an external personal Git remote** (`github.com`, public GitLab, etc.) to the Work Vault. Keep `"external_git_allowed": false` in `.exo-brain.json`.
3. **Sync only to company-managed destinations**:
   - Personal space in **Feishu / Lark Wiki** (private to yourself, `--as user`)
   - Personal space in **Confluence** or company **Notion**
   - Private repo on **company-hosted GitLab / Gitea** (intranet-only)
4. **Never dual-write non-company content** (personal reading, life notes, open-source study) into the company wiki — route those exclusively to your Personal Vault.

---

## Mirror Hierarchy Mapping

Mirror the 4-layer local structure 1-to-1 under a single private root page in your enterprise wiki:

| Local Directory / File | Enterprise Wiki Node | Sync Policy |
| :--- | :--- | :--- |
| `index.md` | Root Index Page | Update grouped category links & timestamp whenever `notes/`, `topics/`, or `raw/` changes |
| `topics/` | `Topics (MOC)` parent page | Dual-write on create/update |
| `notes/` | `Notes` parent page (flat children) | Dual-write on create/update; keep flat under `Notes`, grouped visually on Root Index |
| `raw/` | `Raw Sources` parent page | Dual-write immutable source snapshots; never rewrite body |
| `inbox/` | `Inbox` page | Capture quick mobile thoughts from company app; triage back to local + mirror during weekly review |

---

## Example Mirror Adapters

### Option A: Feishu / Lark Personal Wiki (CLI / MCP)
- Record your private wiki root token and child container tokens (`topics`, `notes`, `raw`, `inbox`) in your **local agent instructions** (outside any public repo).
- Always run CLI commands with user identity (`--as user`) so pages stay scoped to your personal space rather than a shared bot space.
- During weekly reviews, compare local files against remote child nodes to detect and reconcile drift (especially mobile edits made inside the Feishu/Lark app's `Inbox`).

### Option B: Internal GitLab / Gitea (Simplest Team-Ready Option)
- Initialize Git inside the Work Vault and point `origin` strictly to an **intranet hostname** (e.g., `git@git.corp.internal:your-handle/work-kb.git`).
- Because `.exo-brain.json` blocks public hosting domains (`github.com`, `gitlab.com`, `bitbucket.org`, `gitee.com`) when `external_git_allowed: false`, `lint_vault.py` still protects you against misconfigured remotes while permitting your internal Git host.
- If a subset of Work Vault notes later graduates into team documentation, move or publish those notes into a shared internal GitLab repo or team wiki space.

### Option C: Confluence / Notion (Company Workspace)
- Use your workspace's official MCP server or REST API token (stored in local keychain/env vars, never inside the vault).
- Store remote page IDs in a local, gitignored mapping file (e.g., `.mirror-map.json`) rather than polluting note content.

---

## Drift Reconciliation Checklist (Weekly Review)

1. Check remote `Inbox` for items jotted down on mobile → triage into local `notes/` (or `Personal Vault` if non-work) and clear remote `Inbox`.
2. Verify every local `notes/` and `topics/` file has an up-to-date remote mirror page.
3. Verify the remote root index matches local `index.md` category groupings.
4. If the enterprise CLI/SSO session expired, report the exact re-login command instead of silently skipping sync.
