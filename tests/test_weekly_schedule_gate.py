from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github" / "workflows" / "update-weekly.yml").read_text(encoding="utf-8")

class WeeklyScheduleGateTests(unittest.TestCase):
    def test_external_dispatch_remains_supported(self):
        self.assertIn("workflow_dispatch:", WORKFLOW)
        self.assertNotRegex(WORKFLOW, r"(?m)^\s*schedule:\s*$")
        self.assertNotRegex(WORKFLOW, r"(?m)^\s*-\s*cron:")
        self.assertIn("Select the 08:07 Europe/Paris slot", WORKFLOW)
        self.assertIn("force_rebuild:", WORKFLOW)
        self.assertIn("group: c2-main-writers", WORKFLOW)
        self.assertIn("cancel-in-progress: false", WORKFLOW)

    def test_gate_after_checkout_before_any_expensive_build(self):
        self.assertIn("ref: ${{ github.ref_name }}", WORKFLOW)
        self.assertLess(WORKFLOW.index("Checkout current triggering branch"), WORKFLOW.index("python -m scripts.c2_dispatch_gate"))
        self.assertLess(WORKFLOW.index("python -m scripts.c2_dispatch_gate"), WORKFLOW.index("Install dependencies"))
        self.assertIn("steps.gate.outputs.release_tag", WORKFLOW)
        self.assertIn("steps.gate.outputs.action == 'repair-publication'", WORKFLOW)

    def test_bot_triggered_updates_explicitly_dispatch_business_verification(self):
        self.assertIn("actions: write", WORKFLOW)
        self.assertIn("github.actor == 'github-actions[bot]'", WORKFLOW)
        self.assertIn("github.ref_name == github.event.repository.default_branch", WORKFLOW)
        self.assertIn("gh workflow run verify-c2-publication.yml", WORKFLOW)
        self.assertLess(WORKFLOW.index("name: Commit production data, registry and homepage summary together"),
                        WORKFLOW.index("name: Dispatch C2 business verification for bot-triggered updates"))
