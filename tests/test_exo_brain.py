#!/usr/bin/env python3
"""Unit tests for exo-brain init_vault.py and lint_vault.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "skills" / "exo-brain" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import init_vault  # noqa: E402
import lint_vault  # noqa: E402


class TestExoBrain(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_dual_init_and_clean_lint_en_and_zh(self) -> None:
        for lang in ("en", "zh"):
            work_dir = self.root / f"work-{lang}"
            personal_dir = self.root / f"personal-{lang}"
            rc = init_vault.main(
                [
                    "--mode",
                    "dual",
                    "--work-dir",
                    str(work_dir),
                    "--personal-dir",
                    str(personal_dir),
                    "--lang",
                    lang,
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue((work_dir / "AGENTS.md").is_file())
            self.assertTrue((work_dir / "raw" / "README.md").is_file())
            self.assertTrue((personal_dir / ".exo-brain.json").is_file())

            work_report = lint_vault.lint_vault(work_dir)
            personal_report = lint_vault.lint_vault(personal_dir)
            self.assertTrue(work_report["ok"], work_report)
            self.assertEqual(work_report["warnings"], [])
            self.assertTrue(personal_report["ok"], personal_report)
            self.assertEqual(personal_report["warnings"], [])

    def test_init_rejects_same_directory_for_dual_mode(self) -> None:
        same_dir = self.root / "same"
        rc = init_vault.main(["--mode", "dual", "--work-dir", str(same_dir), "--personal-dir", str(same_dir)])
        self.assertEqual(rc, 2)

    def test_init_is_non_destructive_without_force(self) -> None:
        personal_dir = self.root / "personal"
        init_vault.main(["--mode", "personal", "--personal-dir", str(personal_dir)])
        index_md = personal_dir / "index.md"
        index_md.write_text("# Custom Index\n", encoding="utf-8")

        init_vault.main(["--mode", "personal", "--personal-dir", str(personal_dir)])
        self.assertEqual(index_md.read_text(encoding="utf-8"), "# Custom Index\n")

        init_vault.main(["--mode", "personal", "--personal-dir", str(personal_dir), "--force"])
        self.assertIn("Personal Knowledge Base Index", index_md.read_text(encoding="utf-8"))

    def test_bidirectional_raw_and_note_provenance_passes(self) -> None:
        personal_dir = self.root / "personal"
        init_vault.main(["--mode", "personal", "--personal-dir", str(personal_dir)])

        (personal_dir / "raw" / "2026-12-30-sample-paper.md").write_text(
            """---
title: Sample Paper
date: 2026-12-30
source_type: paper
source_url: "https://example.com/paper"
status: compiled
compiled_to:
  - notes/sample-synthesis.md
---

Original immutable text.
""",
            encoding="utf-8",
        )

        (personal_dir / "notes" / "sample-synthesis.md").write_text(
            """---
title: Sample Synthesis
date: 2026-12-30
category: ai
tags:
  - llm
  - wiki
project: knowledge
status: verified
sources:
  - raw/2026-12-30-sample-paper.md
  - https://example.com/paper
---

# Sample Synthesis

Synthesized insight.
""",
            encoding="utf-8",
        )

        (personal_dir / "index.md").write_text(
            """# Personal Knowledge Base Index

## Notes

- [Sample Synthesis](notes/sample-synthesis.md)
- [Raw Guide](raw/README.md)
""",
            encoding="utf-8",
        )

        report = lint_vault.lint_vault(personal_dir)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["warnings"], [])
        self.assertEqual(report["stats"]["notes"], 1)
        self.assertEqual(report["stats"]["raw"], 1)
        self.assertEqual(report["stats"]["uncompiled_raw"], 0)

    def test_catches_disallowed_category_and_provenance_drift(self) -> None:
        personal_dir = self.root / "personal"
        init_vault.main(["--mode", "personal", "--personal-dir", str(personal_dir)])

        # Raw file still marked status: raw and missing compiled_to
        (personal_dir / "raw" / "2026-12-30-article.md").write_text(
            """---
title: Article
date: 2026-12-30
source_type: article
status: raw
compiled_to: []
---

Article body.
""",
            encoding="utf-8",
        )

        # Note with disallowed category 'work' in personal vault + unindexed + one-way provenance
        (personal_dir / "notes" / "bad-note.md").write_text(
            """---
title: Bad Note
date: 2026-12-30
category: work
tags: [oops]
status: active
sources:
  - raw/2026-12-30-article.md
---

See [missing](missing-file.md).
""",
            encoding="utf-8",
        )

        report = lint_vault.lint_vault(personal_dir)
        self.assertFalse(report["ok"])
        error_codes = {e["code"] for e in report["errors"]}
        warn_codes = {w["code"] for w in report["warnings"]}
        self.assertIn("INVALID_CATEGORY", error_codes)
        self.assertIn("BROKEN_LINK", error_codes)
        self.assertIn("ONE_WAY_PROVENANCE", warn_codes)
        self.assertIn("RAW_STATUS_NOT_UPDATED", warn_codes)
        self.assertIn("UNINDEXED_FILE", warn_codes)
        self.assertEqual(report["backlog"]["uncompiled_raw"], ["raw/2026-12-30-article.md"])

    def test_work_vault_blocks_external_public_git_remote(self) -> None:
        work_dir = self.root / "work"
        init_vault.main(["--mode", "work", "--work-dir", str(work_dir)])
        git_dir = work_dir / ".git"
        git_dir.mkdir()
        (git_dir / "config").write_text(
            '[remote "origin"]\n\turl = git@github.com:someone/leaked-work-kb.git\n',
            encoding="utf-8",
        )

        report = lint_vault.lint_vault(work_dir)
        self.assertFalse(report["ok"])
        self.assertIn("WORK_EXTERNAL_GIT", {e["code"] for e in report["errors"]})

        # Intranet corporate git host should be allowed
        (git_dir / "config").write_text(
            '[remote "origin"]\n\turl = git@git.corp.internal:someone/work-kb.git\n',
            encoding="utf-8",
        )
        report_intranet = lint_vault.lint_vault(work_dir)
        self.assertTrue(report_intranet["ok"], report_intranet)

    def test_sensitive_scan_catches_secrets_and_custom_patterns(self) -> None:
        personal_dir = self.root / "personal"
        init_vault.main(["--mode", "personal", "--personal-dir", str(personal_dir)])

        cfg_path = personal_dir / ".exo-brain.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg["forbidden_patterns"] = [r"acme-corp\.internal", r"PROJ-\d+"]
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        fake_aws = "AKIA" + "1234567890ABCDEF"
        (personal_dir / "notes" / "leak.md").write_text(
            f"""---
title: Leak Test
date: 2026-12-30
category: tech
tags: [test]
status: draft
---

Internal link: https://acme-corp.internal/doc
Ticket: PROJ-999
Key: {fake_aws}
""",
            encoding="utf-8",
        )

        report = lint_vault.lint_vault(personal_dir)
        self.assertFalse(report["ok"])
        sens = [e for e in report["errors"] if e["code"] == "SENSITIVE_MATCH"]
        self.assertEqual(len(sens), 3)
        # Ensure raw secret value is never printed in message
        for entry in sens:
            self.assertNotIn(fake_aws, entry["message"])

    def test_binary_size_limit_enforced_in_personal_vault(self) -> None:
        personal_dir = self.root / "personal"
        init_vault.main(["--mode", "personal", "--personal-dir", str(personal_dir)])
        cfg_path = personal_dir / ".exo-brain.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg["max_raw_binary_mb"] = 0.001  # ~1 KB for test speed
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        (personal_dir / "raw" / "huge.bin").write_bytes(b"x" * 2048)
        report = lint_vault.lint_vault(personal_dir)
        self.assertFalse(report["ok"])
        self.assertIn("FILE_TOO_LARGE", {e["code"] for e in report["errors"]})

    def test_code_blocks_do_not_trigger_false_broken_links(self) -> None:
        personal_dir = self.root / "personal"
        init_vault.main(["--mode", "personal", "--personal-dir", str(personal_dir)])
        (personal_dir / "notes" / "code-example.md").write_text(
            """---
title: Code Example
date: 2026-12-30
category: tech
tags: [markdown]
status: active
---

Inline example: `[not a link](does-not-exist.md)`

```markdown
[also not a real link](nonexistent.md)
```
""",
            encoding="utf-8",
        )
        (personal_dir / "index.md").write_text(
            "# Index\n\n- [Code Example](notes/code-example.md)\n- [Raw](raw/README.md)\n",
            encoding="utf-8",
        )

        report = lint_vault.lint_vault(personal_dir)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["warnings"], [])

    def test_cli_strict_exit_code_and_json_output(self) -> None:
        personal_dir = self.root / "personal"
        init_vault.main(["--mode", "personal", "--personal-dir", str(personal_dir)])
        self.assertEqual(lint_vault.main(["--vault", str(personal_dir), "--strict", "--format", "json"]), 0)

        (personal_dir / "notes" / "broken.md").write_text("No frontmatter\n", encoding="utf-8")
        self.assertEqual(lint_vault.main(["--vault", str(personal_dir), "--strict", "--format", "markdown"]), 1)


if __name__ == "__main__":
    unittest.main()
