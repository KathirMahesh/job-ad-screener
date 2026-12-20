import unittest

from job_screener.profile import Profile
from job_screener.tools import GuardrailError, Screening


def verdict(**kw):
    base = {"decision": "apply", "matched_skills": [], "missing_skills": [], "reasons": [], "summary": ""}
    base.update(kw)
    return base


class SkillMatchTest(unittest.TestCase):
    def setUp(self):
        self.s = Screening("ad", Profile.load())

    def test_aliases(self):
        r = self.s.match_skills(["csharp", "dotnet", "MSSQL", "RESTful APIs", "nodejs"])
        self.assertEqual(r["missing"], [])
        self.assertEqual(len(r["have"]), 5)

    def test_learning_and_missing(self):
        r = self.s.match_skills(["React", "Kubernetes", "Python"])
        self.assertEqual(r, {"have": ["Python"], "learning": ["React"], "missing": ["Kubernetes"]})


class GuardrailTest(unittest.TestCase):
    def setUp(self):
        self.s = Screening("Must be an Australian citizen. Python and Go.", Profile.load())

    def test_must_check_eligibility_first(self):
        with self.assertRaisesRegex(GuardrailError, "check_eligibility"):
            self.s.submit_verdict(verdict(decision="skip"))

    def test_blocker_forces_skip(self):
        self.s.check_eligibility()
        with self.assertRaisesRegex(GuardrailError, "must be 'skip'"):
            self.s.submit_verdict(verdict(decision="apply"))
        self.assertEqual(self.s.submit_verdict(verdict(decision="skip")), {"accepted": True})

    def test_cannot_claim_skills_not_in_profile(self):
        s = Screening("Python and Go.", Profile.load())
        s.check_eligibility()
        s.match_skills(["Python", "Go"])
        with self.assertRaisesRegex(GuardrailError, "Go"):
            s.submit_verdict(verdict(matched_skills=["Python", "Go"]))
        self.assertIsNone(s.verdict)

    def test_cannot_claim_unchecked_skills(self):
        s = Screening("Python.", Profile.load())
        s.check_eligibility()
        with self.assertRaisesRegex(GuardrailError, "match_skills"):
            s.submit_verdict(verdict(matched_skills=["Python"]))

    def test_good_verdict_is_accepted(self):
        s = Screening("Python.", Profile.load())
        s.check_eligibility()
        s.match_skills(["python"])
        s.submit_verdict(verdict(matched_skills=["Python"]))
        self.assertEqual(s.verdict["decision"], "apply")

    def test_unknown_tool(self):
        with self.assertRaises(GuardrailError):
            self.s.run_tool("delete_everything", {})

    def test_bad_skills_input(self):
        with self.assertRaises(GuardrailError):
            self.s.run_tool("match_skills", {"skills": "Python"})


if __name__ == "__main__":
    unittest.main()
