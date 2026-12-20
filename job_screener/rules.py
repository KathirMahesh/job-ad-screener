"""Hard eligibility rules, checked in plain Python before any skill matching.

These run the same way with or without the model, so they can be unit-tested
and can never be talked around by a persuasive job ad.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .profile import Profile

BLOCKER = "blocker"
WARNING = "warning"


@dataclass
class Finding:
    rule: str
    severity: str  # "blocker" or "warning"
    evidence: str
    message: str

    def to_dict(self) -> dict:
        return asdict(self)


CITIZENSHIP_PATTERNS = [
    r"australian citizen(?:ship)?",
    r"citizenship (?:is )?required",
    r"permanent resident",
    r"\bPR\b(?: holders?| status| required)",
    r"citizens? (?:or|and) (?:permanent )?residents? only",
]

CLEARANCE_PATTERNS = [
    r"\bNV ?[12]\b",
    r"\bTS-?PA\b",
    r"baseline (?:security )?clearance",
    r"(?:security|government|defence) clearance",
    r"(?:hold|obtain|maintain) (?:an? |a current )?clearance",
]

NO_SPONSORSHIP_PATTERNS = [
    r"(?:no|not offering|unable to (?:offer|provide)) (?:visa )?sponsorship",
    r"sponsorship (?:is )?not (?:available|offered|provided)",
]

# "3+ years experience", "minimum of 5 years' experience", "2-4 years of commercial experience"
EXPERIENCE_PATTERN = re.compile(
    r"(?:minimum (?:of )?|at least )?(\d{1,2})\s*\+?\s*(?:-|–|to)?\s*(?:\d{1,2})?\s*"
    r"(?:years?|yrs?)(?:'|’)?\s+(?:of\s+)?(?:[\w-]+\s+){0,3}?experience",
    re.IGNORECASE,
)


def _first_match(patterns: list[str], text: str) -> str | None:
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            return _context(text, m.start(), m.end())
    return None


def _context(text: str, start: int, end: int, pad: int = 40) -> str:
    snippet = text[max(0, start - pad): end + pad]
    return " ".join(snippet.split())


def required_years(text: str) -> tuple[int, str] | None:
    """Highest minimum-years figure the ad asks for, with its evidence."""
    best: tuple[int, str] | None = None
    for m in EXPERIENCE_PATTERN.finditer(text):
        years = int(m.group(1))
        if best is None or years > best[0]:
            best = (years, _context(text, m.start(), m.end()))
    return best


def check_eligibility(ad_text: str, profile: Profile) -> dict:
    findings: list[Finding] = []
    rights = profile.work_rights

    if not (rights.get("australian_citizen") or rights.get("permanent_resident")):
        evidence = _first_match(CITIZENSHIP_PATTERNS, ad_text)
        if evidence:
            findings.append(Finding(
                "citizenship", BLOCKER, evidence,
                "Role requires Australian citizenship or permanent residency.",
            ))

    if not profile.security_clearance:
        evidence = _first_match(CLEARANCE_PATTERNS, ad_text)
        if evidence:
            findings.append(Finding(
                "security_clearance", BLOCKER, evidence,
                "Role needs a security clearance, which requires citizenship.",
            ))

    if rights.get("needs_sponsorship"):
        evidence = _first_match(NO_SPONSORSHIP_PATTERNS, ad_text)
        if evidence:
            findings.append(Finding(
                "sponsorship", BLOCKER, evidence,
                "Role does not offer visa sponsorship.",
            ))

    exp = required_years(ad_text)
    if exp:
        years, evidence = exp
        if years > profile.max_years_stretch:
            findings.append(Finding(
                "experience", BLOCKER, evidence,
                f"Asks for {years}+ years; profile has {profile.years_experience}.",
            ))
        elif years > profile.years_experience:
            findings.append(Finding(
                "experience", WARNING, evidence,
                f"Asks for {years} years; a stretch but worth applying.",
            ))

    return {
        "eligible": not any(f.severity == BLOCKER for f in findings),
        "findings": [f.to_dict() for f in findings],
    }
