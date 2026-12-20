"""Offline mode on the example ads, and the agent loop against a fake client."""

import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from job_screener.offline import find_skills, screen_offline
from job_screener.profile import Profile

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


class OfflineTest(unittest.TestCase):
    def setUp(self):
        self.profile = Profile.load()

    def run_example(self, name):
        return screen_offline((EXAMPLES / name).read_text(), self.profile)["verdict"]

    def test_junior_dotnet_is_apply_with_gaps(self):
        v = self.run_example("junior_dotnet.txt")
        self.assertEqual(v["decision"], "apply_with_gaps")
        for skill in ["C#", ".NET", "SQL Server", "JavaScript", "Git"]:
            self.assertIn(skill, v["matched_skills"])
        self.assertIn("React", v["missing_skills"])

    def test_defence_role_is_skipped(self):
        self.assertEqual(self.run_example("defence_tester.txt")["decision"], "skip")

    def test_senior_role_is_skipped(self):
        v = self.run_example("senior_backend.txt")
        self.assertEqual(v["decision"], "skip")
        self.assertIn("Kubernetes", v["missing_skills"])

    def test_keyword_scan_does_not_match_inside_words(self):
        found = find_skills("We use JavaScript and C++, not Java.", self.profile)
        self.assertIn("JavaScript", found)
        self.assertIn("C++", found)
        self.assertIn("Java", found)
        self.assertNotIn("C", found)


def tool_use(id_, name, input_):
    return NS(type="tool_use", id=id_, name=name, input=input_)


def response(*blocks, stop="tool_use"):
    return NS(content=list(blocks), stop_reason=stop, model="claude-opus-5-5")


class FakeClient:
    """Replays scripted responses and records every request."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kwargs):
        # Snapshot: the loop keeps appending to the same messages list.
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})
        return self.responses.pop(0)


class AgentLoopTest(unittest.TestCase):
    def setUp(self):
        try:
            from job_screener import agent
        except ImportError:
            self.skipTest("anthropic is not installed")
        self.agent = agent
        self.profile = Profile.load()

    def test_rejected_claim_is_corrected(self):
        client = FakeClient([
            response(tool_use("t1", "check_eligibility", {})),
            response(tool_use("t2", "match_skills", {"skills": ["Python", "Go"]})),
            # First try overclaims Go; the guardrail rejects it.
            response(tool_use("t3", "submit_verdict", {
                "decision": "apply", "matched_skills": ["Python", "Go"],
                "missing_skills": [], "reasons": [], "summary": "x",
            })),
            response(tool_use("t4", "submit_verdict", {
                "decision": "apply_with_gaps", "matched_skills": ["Python"],
                "missing_skills": ["Go"], "reasons": ["No Go"], "summary": "ok",
            })),
        ])
        result = self.agent.screen_with_claude("Python and Go developer.", self.profile, client)

        self.assertEqual(result["verdict"]["matched_skills"], ["Python"])
        self.assertEqual(len(client.requests), 4)
        rejected = client.requests[3]["messages"][-1]["content"][0]
        self.assertTrue(rejected["is_error"])
        self.assertIn("Go", rejected["content"])
        self.assertEqual(client.requests[0]["model"], "claude-opus-5-5")

    def test_refusal_stops(self):
        client = FakeClient([response(stop="refusal")])
        with self.assertRaises(self.agent.ScreeningFailed):
            self.agent.screen_with_claude("ad", self.profile, client)

    def test_gives_up_after_max_turns(self):
        client = FakeClient([response(tool_use(f"t{i}", "check_eligibility", {}))
                             for i in range(self.agent.MAX_TURNS)])
        with self.assertRaises(self.agent.ScreeningFailed):
            self.agent.screen_with_claude("ad", self.profile, client)


if __name__ == "__main__":
    unittest.main()
