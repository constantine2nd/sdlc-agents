"""agents/design-review branch: sdlc-design-reviewer exists, cannot change files, and PIPELINE.md runs it before gate 2."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def collapse(text):
    return " ".join(text.split())


class DesignReviewer(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join("agents", "sdlc-design-reviewer.md"))
        self.front = self.text.split("---")[1]

    def test_it_is_read_only(self):
        tools = re.search(r"^tools: (.*)$", self.front, re.M).group(1).split(", ")
        self.assertEqual(tools, ["Read", "Grep", "Glob", "Bash"])
        self.assertIn("Never edit files.", self.text)

    def test_it_runs_under_the_guard_and_the_run_log(self):
        self.assertIn('guard.py"', self.front)
        self.assertIn('run_log.py"', self.front)
        self.assertIn("model: opus", self.front)

    def test_report_has_a_verdict_and_findings_with_scenarios(self):
        report = collapse(self.text.split("## Final report (your reply)")[1])
        self.assertIn("Verdict: READY / NEEDS CHANGES", report)
        for part in ("blocking first", "the scenario", "the change you propose to the spec"):
            self.assertIn(part, report)

    def test_it_checks_every_link_of_a_chain(self):  # the attested-capture forged-chain hole
        self.assertIn("is every link of a chain checked", collapse(self.text))


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.text = collapse(read("PIPELINE.md"))

    def test_it_runs_before_gate_2(self):
        start = self.text.index("2. **sdlc-spec-writer**")
        review = self.text.index("**sdlc-design-reviewer**, before gate 2", start)
        gate = self.text.index("→ **GATE 2:**", start)
        self.assertLess(review, gate)
        self.assertIn("the design review's verdict and findings", self.text[gate:])

    def test_findings_always_wait_for_the_person(self):
        self.assertIn("A design review finding is about security or data, so it always waits for me.", self.text)

    def test_security_amendments_go_to_it(self):
        self.assertIn("An amendment that changes a security or data requirement goes to sdlc-design-reviewer",
                      self.text)

    def test_readme_lists_it(self):
        self.assertIn("[sdlc-design-reviewer](agents/sdlc-design-reviewer.md)", read("README.md"))


if __name__ == "__main__":
    unittest.main()
