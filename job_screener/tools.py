"""Plain Python tools the agent can call, plus the guardrails on its verdict.

The model only proposes. Every claim it makes about the candidate is checked
here against the profile before a verdict is accepted.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import rules
from .profile import Profile, normalise

DECISIONS = ("apply", "apply_with_gaps", "skip")

TOOL_DEFINITIONS = [
    {
        "name": "check_eligibility",
        "description": (
            "Run the hard eligibility rules (citizenship, security clearance, visa "
            "sponsorship, years of experience) on the job ad. Call this first, before "
            "anything else. Takes no input: the ad is already loaded."
        ),
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False,
        },
    },
    {
        "name": "match_skills",
        "description": (
            "Check which skills the candidate really has. Pass every skill, language, "
            "tool or technology the ad asks for, exactly as the ad words it. Returns "
            "'have', 'learning' and 'missing'. Only skills in 'have' may be claimed."
        ),
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "skills": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["skills"],
            "additionalProperties": False,
        },
    },
    {
        "name": "submit_verdict",
        "description": (
            "Submit the final screening verdict. 'skip' if any eligibility blocker was "
            "found. matched_skills may only contain skills match_skills returned in "
            "'have'. The verdict is checked and rejected if it breaks these rules."
        ),
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "decision": {"type": "string", "enum": list(DECISIONS)},
                "matched_skills": {"type": "array", "items": {"type": "string"}},
                "missing_skills": {"type": "array", "items": {"type": "string"}},
                "reasons": {"type": "array", "items": {"type": "string"}},
                "summary": {"type": "string"},
            },
            "required": ["decision", "matched_skills", "missing_skills", "reasons", "summary"],
            "additionalProperties": False,
        },
    },
]


class GuardrailError(ValueError):
    """A verdict broke a rule; the message is sent back to the model."""


@dataclass
class Screening:
    """State for one job ad: what the tools found and the accepted verdict."""

    ad_text: str
    profile: Profile
    eligibility: dict | None = None
    confirmed_skills: set[str] = field(default_factory=set)
    verdict: dict | None = None

    # --- tools -------------------------------------------------------------

    def check_eligibility(self) -> dict:
        self.eligibility = rules.check_eligibility(self.ad_text, self.profile)
        return self.eligibility

    def match_skills(self, skills: list[str]) -> dict:
        have, learning, missing = [], [], []
        for skill in skills:
            if self.profile.has_skill(skill):
                have.append(skill)
                self.confirmed_skills.add(normalise(skill))
            elif self.profile.is_learning(skill):
                learning.append(skill)
            else:
                missing.append(skill)
        return {"have": have, "learning": learning, "missing": missing}

    def submit_verdict(self, verdict: dict) -> dict:
        self.validate_verdict(verdict)
        self.verdict = verdict
        return {"accepted": True}

    # --- guardrails --------------------------------------------------------

    def validate_verdict(self, verdict: dict) -> None:
        if self.eligibility is None:
            raise GuardrailError("Call check_eligibility before submitting a verdict.")

        decision = verdict.get("decision")
        if decision not in DECISIONS:
            raise GuardrailError(f"decision must be one of {DECISIONS}.")

        if not self.eligibility["eligible"] and decision != "skip":
            blockers = [f["message"] for f in self.eligibility["findings"] if f["severity"] == "blocker"]
            raise GuardrailError(
                "Eligibility blockers were found, so the decision must be 'skip': "
                + "; ".join(blockers)
            )

        unverified = [
            s for s in verdict.get("matched_skills", [])
            if not self.profile.has_skill(s)
        ]
        if unverified:
            raise GuardrailError(
                "These are not skills the candidate has, so they cannot be claimed: "
                + ", ".join(unverified)
                + ". Move them to missing_skills."
            )

        unchecked = [
            s for s in verdict.get("matched_skills", [])
            if normalise(s) not in self.confirmed_skills
        ]
        if unchecked:
            raise GuardrailError(
                "Check these with match_skills before claiming them: " + ", ".join(unchecked)
            )

    # --- dispatch ----------------------------------------------------------

    def run_tool(self, name: str, tool_input: dict) -> dict:
        if name == "check_eligibility":
            return self.check_eligibility()
        if name == "match_skills":
            skills = tool_input.get("skills")
            if not isinstance(skills, list) or not all(isinstance(s, str) for s in skills):
                raise GuardrailError("skills must be a list of strings.")
            return self.match_skills(skills)
        if name == "submit_verdict":
            return self.submit_verdict(tool_input)
        raise GuardrailError(f"Unknown tool: {name}")
