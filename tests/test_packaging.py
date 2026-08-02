"""The repository's own metadata: plugin, marketplace, settings, docs.

These files are only exercised by Claude Code and by pip, so nothing else would
notice if a rename quietly broke one of them.
"""

import json
import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def frontmatter(path: Path) -> dict:
    """Parse the leading ``---`` block of a markdown file."""
    lines = path.read_text(encoding="utf-8").split("\n")
    if lines[0].strip() != "---":
        return {}
    end = lines.index("---", 1)
    data = {}
    for line in lines[1:end]:
        if ":" in line:
            key, _, value = line.partition(":")
            data[key.strip()] = value.strip()
    return data


class PluginTest(unittest.TestCase):
    manifest = ROOT / "plugin" / ".claude-plugin" / "plugin.json"
    marketplace = ROOT / ".claude-plugin" / "marketplace.json"

    def test_manifest_is_valid(self):
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "opossum")
        self.assertTrue(data["description"])
        self.assertRegex(data["version"], r"^\d+\.\d+\.\d+$")

    def test_manifest_version_matches_the_package(self):
        from opossum import __version__

        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        self.assertEqual(data["version"], __version__)

    def test_marketplace_points_at_the_plugin(self):
        data = json.loads(self.marketplace.read_text(encoding="utf-8"))
        self.assertTrue(data["name"])
        self.assertTrue(data["owner"]["name"])
        entries = data["plugins"]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertTrue(entry["source"].startswith("./"))
        source = ROOT / entry["source"]
        self.assertTrue(source.is_dir(), f"{entry['source']} does not exist")
        self.assertTrue((source / ".claude-plugin" / "plugin.json").is_file())

    def test_plugin_is_self_contained(self):
        """Installed plugins are copied, so they cannot reach outside themselves."""
        plugin = ROOT / "plugin"
        for path in plugin.rglob("*.md"):
            body = path.read_text(encoding="utf-8")
            self.assertNotIn(
                "](../", body, f"{path.relative_to(ROOT)} references a file outside the plugin"
            )

    def test_skills_and_commands_have_descriptions(self):
        markdown = list((ROOT / "plugin" / "skills").rglob("SKILL.md"))
        markdown += list((ROOT / "plugin" / "commands").glob("*.md"))
        self.assertGreaterEqual(len(markdown), 3)
        for path in markdown:
            with self.subTest(file=path.name):
                data = frontmatter(path)
                self.assertTrue(
                    data.get("description"), f"{path.relative_to(ROOT)} has no description"
                )

    def test_the_skill_documents_the_commands_that_exist(self):
        from opossum.cli import build_parser

        skill = (ROOT / "plugin" / "skills" / "awesome-list" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        actions = build_parser()._subparsers._group_actions[0]
        for name in actions.choices:
            if name in ("remove", "list", "format"):  # aliases
                continue
            with self.subTest(command=name):
                self.assertTrue(
                    f"opossum {name}" in skill,
                    f"the skill never shows 'opossum {name}'",
                )


class ProjectSettingsTest(unittest.TestCase):
    settings = ROOT / ".claude" / "settings.json"

    def test_settings_are_valid_json(self):
        json.loads(self.settings.read_text(encoding="utf-8"))

    def test_the_edit_hook_points_at_an_executable_script(self):
        data = json.loads(self.settings.read_text(encoding="utf-8"))
        hooks = data["hooks"]["PostToolUse"]
        commands = [h["command"] for group in hooks for h in group["hooks"]]
        self.assertTrue(commands)
        for command in commands:
            relative = command.replace('"$CLAUDE_PROJECT_DIR"/', "").replace(
                "$CLAUDE_PROJECT_DIR/", ""
            )
            script = ROOT / relative
            self.assertTrue(script.is_file(), f"{relative} is missing")
            self.assertTrue(os.access(script, os.X_OK), f"{relative} is not executable")

    def test_verify_command_exists(self):
        command = ROOT / ".claude" / "commands" / "verify.md"
        self.assertTrue(command.is_file())
        self.assertTrue(frontmatter(command).get("description"))


class DocumentationTest(unittest.TestCase):
    def test_claude_md_points_at_the_gate(self):
        body = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("tools/check.py", body)
        self.assertIn("invariants", body.lower())

    def test_readme_documents_every_command(self):
        from opossum.cli import build_parser

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        actions = build_parser()._subparsers._group_actions[0]
        for name in actions.choices:
            if name in ("remove", "list", "format"):
                continue
            with self.subTest(command=name):
                self.assertTrue(
                    f"opossum {name}" in readme,
                    f"README.md never shows 'opossum {name}'",
                )

    def test_check_script_is_executable(self):
        self.assertTrue(os.access(ROOT / "tools" / "check.py", os.X_OK))


if __name__ == "__main__":
    unittest.main()
