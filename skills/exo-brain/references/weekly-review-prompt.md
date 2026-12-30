# Weekly Review Automation Prompts

Copy and adapt one of the prompts below into your scheduler (Orca Automations, cron + Claude Code / Codex CLI, or OpenCode) to run a weekly knowledge base lint and curation pass (recommended: every Monday at 09:00 local time).

---

## English Prompt Template

```text
Weekly Knowledge Base Review:
1. Run deterministic lint first:
   python3 <path-to-exo-brain>/scripts/lint_vault.py --vault <WORK_KB_DIR> --vault <PERSONAL_KB_DIR> --format markdown
2. Triage `inbox/` in both vaults (and any configured intranet wiki Inbox):
   - Archive unambiguous items into `notes/` (routing company-internal items strictly to Work KB and non-company items strictly to Personal KB).
   - List ambiguous items for owner confirmation.
3. Review uncompiled `raw/` sources (`status: raw`):
   - Summarize pending items and propose or perform compilation into `notes/` with `sources` backlinks.
   - Never modify `raw/` body text; only update frontmatter `status` and `compiled_to`.
4. Fix or flag structural issues reported by `lint_vault.py`:
   - Broken links, `raw/compiled_to <-> notes/sources` mismatches, missing frontmatter/category, orphan notes missing from `index.md`, duplicate or contradictory notes, and stale conclusions.
5. Sync & security checks:
   - If Personal KB changed, run `--check-sensitive --strict` and inspect `git diff` before committing/pushing.
   - If Work KB uses an intranet wiki mirror, reconcile drift (never push Work KB to external GitHub).
6. Output a concise Markdown summary. If everything is healthy with zero backlog or issues, reply in 1–2 sentences confirming no action is needed.
```

---

## 中文巡检 Prompt 模板

```text
每周知识库巡检：
1. 先运行确定性巡检脚本：
   python3 <exo-brain路径>/scripts/lint_vault.py --vault <工作库目录> --vault <个人库目录> --format markdown
2. 处理双库（及企业内网 Wiki 镜像）中的 `inbox/`：
   - 归属明确的条目直接整理进 `notes/`（涉公司内容仅进工作库，非公司通用内容仅进个人库）；有歧义的列出清单待确认。
3. 检查 `raw/` 中尚未提炼（`status: raw`）的原始资料：
   - 给出提炼建议或直接提炼进 `notes/` 并补齐 `sources` 回链；严禁改写 `raw/` 正文原文，仅更新其 frontmatter 的 `status` 与 `compiled_to`。
4. 修复或汇报结构性问题：
   - 断链、`raw/compiled_to ↔ notes/sources` 双向溯源不一致、缺失 frontmatter/`category`、`index.md` 遗漏、重复/重叠笔记、过期或相互矛盾的结论。
5. 同步与安全检查：
   - 个人库若有更新，先跑 `--check-sensitive --strict` 并审阅 `git diff`，确认无敏感信息后再提交推送。
   - 工作库若配置了企业内网 Wiki 镜像，核对本地与远端漂移并同步（严禁推送到外部个人 GitHub）。
6. 输出简洁中文巡检简报；若无新增待处理项且全部健康，仅用一两句话简短报平安。
```
