import unittest
from pathlib import Path

from job_screener.chat import run
from job_screener.profile import Profile

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def chat(*lines):
    out = []
    session = run(Profile.load(), iter(lines), say=out.append)
    return session, "\n".join(out[1:])  # skip the welcome text


def ad_lines(name):
    return (EXAMPLES / name).read_text().splitlines()


class ChatTest(unittest.TestCase):
    def test_screens_ad_ended_with_done(self):
        s, out = chat(*ad_lines("junior_dotnet.txt"), "/done")
        self.assertEqual(s.count, 1)
        self.assertIn("Ad 1: APPLY (with gaps)", out)
        self.assertIn("Missing 1: React", out)

    def test_two_blank_lines_end_an_ad_and_single_blanks_do_not(self):
        s, out = chat("Junior developer", "", "Python and SQL", "", "", "quit")
        self.assertEqual(s.count, 1)
        self.assertIn("Python", out)
        self.assertIn("SQL", out)

    def test_several_ads_in_a_row(self):
        s, out = chat(*ad_lines("defence_tester.txt"), "/done",
                      *ad_lines("senior_backend.txt"), "/done")
        self.assertEqual(s.count, 2)
        self.assertIn("Ad 1: SKIP", out)
        self.assertIn("Ad 2: SKIP", out)

    def test_why_quotes_the_ad(self):
        _, out = chat(*ad_lines("defence_tester.txt"), "/done", "why")
        self.assertIn("BLOCKER: Role requires Australian citizenship", out)
        self.assertIn("from the ad:", out)

    def test_why_when_eligible(self):
        _, out = chat(*ad_lines("junior_dotnet.txt"), "/done", "why")
        self.assertIn("No deal-breakers", out)

    def test_gaps_splits_learning_from_new(self):
        _, out = chat("React, Kubernetes and Python", "/done", "gaps")
        self.assertIn("Already learning: React", out)
        self.assertIn("Not started: Kubernetes", out)

    def test_have(self):
        _, out = chat("Python and Go", "/done", "have")
        self.assertIn("From this ad you have: Python", out)

    def test_follow_up_before_any_ad(self):
        _, out = chat("why")
        self.assertIn("Paste a job ad first.", out)

    def test_quit_stops_reading(self):
        s, out = chat("quit", "Python developer", "/done")
        self.assertEqual(s.count, 0)
        self.assertIn("Bye.", out)

    def test_command_words_inside_an_ad_are_part_of_the_ad(self):
        s, _ = chat("Junior tester", "help", "Selenium", "/done")
        self.assertEqual(s.count, 1)
        self.assertIn("Selenium", s.last["verdict"]["matched_skills"])

    def test_end_of_input_screens_what_was_pasted(self):
        s, _ = chat("Python developer")
        self.assertEqual(s.count, 1)


if __name__ == "__main__":
    unittest.main()
