import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class InstallerStaticTests(unittest.TestCase):
    def setUp(self):
        self.installer = (ROOT / "packaging" / "installer.iss").read_text(encoding="utf-8")

    def test_installer_contains_ai_choice_page(self):
        self.assertIn("CreateCustomPage", self.installer)
        self.assertIn("Choose your AI client", self.installer)
        self.assertIn("GPT / ChatGPT", self.installer)
        self.assertIn("Claude Desktop", self.installer)

    def test_installer_persists_ai_client_choice(self):
        self.assertIn('ValueName: "AIClient"; ValueData: "gpt"', self.installer)
        self.assertIn('ValueName: "AIClient"; ValueData: "claude"', self.installer)
        self.assertIn('ValueName: "InstallModeVersion"; ValueData: "1"', self.installer)

    def test_claude_msix_fix_is_claude_only(self):
        self.assertIn("fix_claude_msix.ps1", self.installer)
        self.assertIn("Check: IsClaudeMode", self.installer)

    def test_gpt_is_default_choice(self):
        self.assertIn("GPTOption.Checked := True", self.installer)
        self.assertIn("function IsGPTMode", self.installer)

    def test_ai_choice_cards_are_mutually_exclusive(self):
        self.assertIn("ClaudeOption.Checked := False", self.installer)
        self.assertIn("GPTOption.Checked := False", self.installer)

    def test_organization_palette_is_present(self):
        self.assertIn("ColorAccent = $006D7500", self.installer)
        self.assertIn("ColorHighlight = $0095D286", self.installer)
        self.assertIn("ColorHeader = $003F2E0C", self.installer)
        self.assertIn("ColorSoftBackground = $00E8DCC9", self.installer)
        self.assertIn("ColorDarkText = $00593818", self.installer)

    def test_installer_excludes_python_cache_files(self):
        self.assertIn('Excludes: "__pycache__\\*,*.pyc"', self.installer)


if __name__ == "__main__":
    unittest.main()
