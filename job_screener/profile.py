"""Candidate profile and skill-name normalisation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PROFILE = Path(__file__).with_name("profile.json")

# Different ways job ads spell the same skill -> one canonical key.
ALIASES = {
    "csharp": "c#",
    "c sharp": "c#",
    "dotnet": ".net",
    "net": ".net",
    ".net core": ".net",
    "asp.net core": "asp.net",
    "js": "javascript",
    "ecmascript": "javascript",
    "node": "node.js",
    "nodejs": "node.js",
    "rest": "rest apis",
    "rest api": "rest apis",
    "restful apis": "rest apis",
    "restful api": "rest apis",
    "mssql": "sql server",
    "microsoft sql server": "sql server",
    "t-sql": "sql server",
    "amazon web services": "aws",
    "microsoft azure": "azure",
    "selenium webdriver": "selenium",
    "manual qa": "manual testing",
    "test automation": "automated testing",
    "automation testing": "automated testing",
    "bug reporting": "defect reporting",
    "o365": "microsoft 365",
    "office 365": "microsoft 365",
    "ml": "machine learning",
    "anthropic api": "claude api",
    "ts": "typescript",
    "reactjs": "react",
    "react.js": "react",
}


def normalise(skill: str) -> str:
    key = re.sub(r"\s+", " ", skill.strip().lower())
    return ALIASES.get(key, key)


@dataclass
class Profile:
    name: str
    years_experience: float
    max_years_stretch: float
    work_rights: dict
    security_clearance: str | None
    skills: list[str]
    learning: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path = DEFAULT_PROFILE) -> "Profile":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            name=data["name"],
            years_experience=float(data["years_experience"]),
            max_years_stretch=float(data["max_years_stretch"]),
            work_rights=data["work_rights"],
            security_clearance=data.get("security_clearance"),
            skills=data["skills"],
            learning=data.get("learning", []),
        )

    def has_skill(self, skill: str) -> bool:
        return normalise(skill) in {normalise(s) for s in self.skills}

    def is_learning(self, skill: str) -> bool:
        return normalise(skill) in {normalise(s) for s in self.learning}
