"""Offline mode: the same rules and skill matching, no API call.

Skills are found by keyword scan instead of by the model, so it is less
thorough, but it runs anywhere and costs nothing.
"""

from __future__ import annotations

import re

from .profile import ALIASES, Profile
from .tools import Screening

# Common skills that appear in junior dev / test / IT ads, beyond the profile.
EXTRA_VOCAB = [
    "React", "Angular", "Vue", "TypeScript", "Go", "Rust", "Kotlin", "Swift", "PHP", "Ruby",
    "Spring Boot", "Django", "Flask", "Kubernetes", "Terraform", "GCP", "PostgreSQL",
    "MongoDB", "Redis", "Kafka", "GraphQL", "Cypress", "Playwright", "JUnit", "pytest",
    "Jenkins", "GitHub Actions", "CI/CD", "ServiceNow", "Active Directory", "PowerShell",
    "Power BI", "Tableau", "Salesforce", "SAP",
]


def _term_pattern(term: str) -> re.Pattern:
    # Word-ish boundaries that still work for "C#", ".NET", "C++", "Node.js".
    return re.compile(r"(?<![\w.+#])" + re.escape(term) + r"(?![\w+#])", re.IGNORECASE)


def find_skills(ad_text: str, profile: Profile) -> list[str]:
    vocab = list(profile.skills) + list(profile.learning) + EXTRA_VOCAB + list(ALIASES)
    found: list[str] = []
    seen: set[str] = set()
    for term in sorted(vocab, key=len, reverse=True):
        if term.lower() in {"c", "net", "js", "ts", "ml", "rest", "node", "go"}:
            continue  # too ambiguous for a plain keyword scan
        if _term_pattern(term).search(ad_text) and term.lower() not in seen:
            found.append(term)
            seen.add(term.lower())
    return found


def screen_offline(ad_text: str, profile: Profile) -> dict:
    s = Screening(ad_text, profile)
    eligibility = s.check_eligibility()
    skills = s.match_skills(find_skills(ad_text, profile))

    if not eligibility["eligible"]:
        decision = "skip"
    elif not skills["missing"] and not skills["learning"]:
        decision = "apply"
    else:
        decision = "apply_with_gaps"

    reasons = [f["message"] for f in eligibility["findings"]]
    if skills["have"]:
        reasons.append(f"Matches {len(skills['have'])} skill(s) the ad names.")
    if skills["missing"] or skills["learning"]:
        reasons.append(f"{len(skills['missing']) + len(skills['learning'])} skill gap(s).")

    verdict = {
        "decision": decision,
        "matched_skills": skills["have"],
        "missing_skills": skills["missing"] + skills["learning"],
        "reasons": reasons,
        "summary": "Offline keyword screening (no model call).",
    }
    s.submit_verdict(verdict)  # same guardrails as the agent
    return {"verdict": verdict, "eligibility": eligibility, "mode": "offline"}
