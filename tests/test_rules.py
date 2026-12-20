import unittest

from job_screener.profile import Profile
from job_screener.rules import check_eligibility, required_years


def blockers(result):
    return [f["rule"] for f in result["findings"] if f["severity"] == "blocker"]


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.profile = Profile.load()

    def test_clean_ad_is_eligible(self):
        r = check_eligibility("Junior developer, graduates welcome. Full working rights.", self.profile)
        self.assertTrue(r["eligible"])
        self.assertEqual(r["findings"], [])

    def test_citizenship_is_a_blocker(self):
        r = check_eligibility("Applicants must be an Australian citizen.", self.profile)
        self.assertFalse(r["eligible"])
        self.assertIn("citizenship", blockers(r))

    def test_permanent_resident_is_a_blocker(self):
        r = check_eligibility("Open to citizens and permanent residents only.", self.profile)
        self.assertIn("citizenship", blockers(r))

    def test_clearance_is_a_blocker(self):
        for text in ["Must hold NV1.", "Baseline clearance required.", "TS-PA highly regarded"]:
            with self.subTest(text=text):
                self.assertIn("security_clearance", blockers(check_eligibility(text, self.profile)))

    def test_clearance_ok_if_profile_has_one(self):
        self.profile.security_clearance = "Baseline"
        r = check_eligibility("Baseline clearance required.", self.profile)
        self.assertNotIn("security_clearance", blockers(r))

    def test_citizenship_ok_if_profile_is_citizen(self):
        self.profile.work_rights["australian_citizen"] = True
        r = check_eligibility("Must be an Australian citizen.", self.profile)
        self.assertTrue(r["eligible"])

    def test_no_sponsorship_only_matters_if_sponsorship_needed(self):
        text = "We are unable to offer visa sponsorship."
        self.assertTrue(check_eligibility(text, self.profile)["eligible"])
        self.profile.work_rights["needs_sponsorship"] = True
        self.assertIn("sponsorship", blockers(check_eligibility(text, self.profile)))

    def test_experience_parsing(self):
        cases = {
            "3+ years experience": 3,
            "minimum of 5 years' experience in Java": 5,
            "2-4 years of commercial experience": 2,
            "at least 1 year experience": 1,
            "10 yrs of backend experience": 10,
        }
        for text, years in cases.items():
            with self.subTest(text=text):
                self.assertEqual(required_years(text)[0], years)

    def test_no_experience_figure(self):
        self.assertIsNone(required_years("We are a 5 year old company."))

    def test_experience_thresholds(self):
        self.assertTrue(check_eligibility("1 year of experience", self.profile)["eligible"])
        warn = check_eligibility("2 years experience", self.profile)
        self.assertTrue(warn["eligible"])
        self.assertEqual(warn["findings"][0]["severity"], "warning")
        self.assertIn("experience", blockers(check_eligibility("5+ years experience", self.profile)))

    def test_highest_experience_figure_wins(self):
        r = check_eligibility("1 year Python experience and 4 years of Java experience", self.profile)
        self.assertIn("experience", blockers(r))


if __name__ == "__main__":
    unittest.main()
