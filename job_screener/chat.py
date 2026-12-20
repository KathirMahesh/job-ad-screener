"""Chat mode: paste job ads one after another and ask about the last verdict.

Runs offline (rules + keyword matching), so it needs no API key or credits.
Input and output are passed in, so the whole conversation can be tested.
"""

from __future__ import annotations

from typing import Callable, Iterator

from .offline import screen_offline
from .profile import Profile

LABELS = {"apply": "APPLY", "apply_with_gaps": "APPLY (with gaps)", "skip": "SKIP"}

HELP = """Paste a job ad, then type /done on its own line (or press Enter on two empty lines).

After a verdict you can ask:
  why       what decided it, with the lines from the ad
  gaps      the skills you're missing, and which you're already learning
  have      the skills from the ad that you have
  skills    everything in your profile
  help      this message
  quit      leave chat mode"""

COMMANDS = {
    "why": "why", "reason": "why", "reasons": "why", "why?": "why",
    "gaps": "gaps", "gap": "gaps", "missing": "gaps", "learn": "gaps", "what should i learn": "gaps",
    "have": "have", "matched": "have", "match": "have",
    "skills": "skills", "profile": "skills", "my skills": "skills",
    "help": "help", "?": "help",
    "quit": "quit", "exit": "quit", "bye": "quit", "q": "quit",
}


class Chat:
    def __init__(self, profile: Profile, say: Callable[[str], None] = print):
        self.profile = profile
        self.say = say
        self.last: dict | None = None
        self.count = 0

    # --- replies -----------------------------------------------------------

    def screen(self, ad_text: str) -> None:
        self.last = screen_offline(ad_text, self.profile)
        self.count += 1
        v = self.last["verdict"]
        blockers = [f for f in self.last["eligibility"]["findings"] if f["severity"] == "blocker"]
        lines = [f"Ad {self.count}: {LABELS[v['decision']]}"]
        if blockers:
            lines.append("  Blocked: " + "; ".join(f["message"] for f in blockers))
        if v["matched_skills"]:
            lines.append(f"  You have {len(v['matched_skills'])}: {', '.join(v['matched_skills'])}")
        if v["missing_skills"]:
            lines.append(f"  Missing {len(v['missing_skills'])}: {', '.join(v['missing_skills'])}")
        if not v["matched_skills"] and not v["missing_skills"]:
            lines.append("  No skills I know were named in this ad.")
        lines.append("Ask: why, gaps, have - or paste the next ad.")
        self.say("\n".join(lines))

    def why(self) -> None:
        findings = self.last["eligibility"]["findings"]
        v = self.last["verdict"]
        if not findings:
            msg = ["No deal-breakers: no citizenship, clearance, sponsorship or experience problems found."]
        else:
            msg = []
            for f in findings:
                msg.append(f"{f['severity'].upper()}: {f['message']}")
                msg.append(f"  from the ad: \"{f['evidence']}\"")
        if v["decision"] == "apply_with_gaps":
            msg.append(f"Eligible, but {len(v['missing_skills'])} skill(s) missing - type gaps to see them.")
        elif v["decision"] == "apply":
            msg.append("Eligible, and you have every skill it names.")
        self.say("\n".join(msg))

    def gaps(self) -> None:
        missing = self.last["verdict"]["missing_skills"]
        if not missing:
            self.say("No gaps: you have every skill this ad names.")
            return
        learning = [s for s in missing if self.profile.is_learning(s)]
        new = [s for s in missing if not self.profile.is_learning(s)]
        msg = []
        if learning:
            msg.append(f"Already learning: {', '.join(learning)}")
        if new:
            msg.append(f"Not started: {', '.join(new)}")
        self.say("\n".join(msg))

    def have(self) -> None:
        have = self.last["verdict"]["matched_skills"]
        self.say(f"From this ad you have: {', '.join(have)}" if have else "None of the skills this ad names.")

    def skills(self) -> None:
        msg = f"Your skills: {', '.join(self.profile.skills)}"
        if self.profile.learning:
            msg += f"\nLearning: {', '.join(self.profile.learning)}"
        self.say(msg)

    # --- routing -----------------------------------------------------------

    def handle_command(self, text: str) -> bool:
        """Run a follow-up command. Returns False when the user wants to quit."""
        cmd = COMMANDS.get(text.strip().lower().lstrip("/"))
        if cmd == "quit":
            self.say("Bye.")
            return False
        if cmd == "help":
            self.say(HELP)
        elif cmd == "skills":
            self.skills()
        elif cmd in ("why", "gaps", "have"):
            if self.last is None:
                self.say("Paste a job ad first.")
            else:
                getattr(self, cmd)()
        return True


def is_command(line: str) -> bool:
    return line.strip().lower().lstrip("/") in COMMANDS


def run(profile: Profile, lines: Iterator[str], say: Callable[[str], None] = print,
        prompt: Callable[[], None] = lambda: None) -> Chat:
    """Drive a chat from an iterator of input lines (stdin in real use)."""
    chat = Chat(profile, say)
    say("Job ad screener - chat mode (offline, no credits needed).\n" + HELP)
    buffer: list[str] = []
    blank_run = 0
    prompt()

    def flush() -> None:
        ad = "\n".join(buffer).strip()
        buffer.clear()
        if ad:
            chat.screen(ad)

    for raw in lines:
        line = raw.rstrip("\n")

        # A command on its own, outside an ad being pasted.
        if not buffer and is_command(line):
            if not chat.handle_command(line):
                return chat
            prompt()
            continue

        if line.strip().lower() == "/done":
            flush()
            blank_run = 0
            prompt()
            continue

        if not line.strip():
            blank_run += 1
            if blank_run >= 2 and buffer:
                flush()
                blank_run = 0
                prompt()
            elif buffer:
                buffer.append("")
            continue

        blank_run = 0
        buffer.append(line)

    flush()  # end of input (Ctrl-D) screens whatever was pasted
    return chat
