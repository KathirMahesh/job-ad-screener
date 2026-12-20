"""The Claude tool-use loop.

Claude reads the ad and decides which skills it asks for; the Python tools
decide what is true about the candidate. The loop ends only when a verdict
passes the guardrails.
"""

from __future__ import annotations

import json

import anthropic

from .profile import Profile
from .tools import TOOL_DEFINITIONS, GuardrailError, Screening

MODEL = "claude-opus-5-5"
MAX_TURNS = 8

SYSTEM_PROMPT = """You screen job ads for one candidate, a junior software developer and tester.

Work in this order:
1. Call check_eligibility. Its blockers are final: if it finds one, the decision is "skip".
2. Read the ad and call match_skills once with every skill, language, tool and technology it asks for, worded as the ad words them.
3. Call submit_verdict. Use "apply" when the candidate has the core skills, "apply_with_gaps" when they are eligible but missing some, "skip" when blocked or clearly a poor fit.

Only claim skills that match_skills returned under "have". Never guess what the candidate knows. If submit_verdict returns an error, fix the verdict and submit again.
Keep reasons short and specific to this ad."""


class ScreeningFailed(RuntimeError):
    pass


def screen_with_claude(
    ad_text: str,
    profile: Profile,
    client: anthropic.Anthropic | None = None,
) -> dict:
    client = client or anthropic.Anthropic()
    screening = Screening(ad_text, profile)
    messages: list = [{
        "role": "user",
        "content": f"Screen this job ad.\n\n<job_ad>\n{ad_text}\n</job_ad>",
    }]

    for _ in range(MAX_TURNS):
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            messages=messages,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )

        if response.stop_reason == "refusal":
            raise ScreeningFailed("The model declined to screen this ad.")
        if response.stop_reason == "max_tokens":
            raise ScreeningFailed("The response was cut off (max_tokens).")

        messages.append({"role": "assistant", "content": response.content})

        tool_uses = [b for b in response.content if b.type == "tool_use"]
        if not tool_uses:
            if screening.verdict:
                break
            messages.append({
                "role": "user",
                "content": "You have not submitted a verdict yet. Call submit_verdict.",
            })
            continue

        results = []
        for block in tool_uses:
            try:
                output = screening.run_tool(block.name, block.input)
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(output),
                })
            except GuardrailError as err:
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(err),
                    "is_error": True,
                })
        messages.append({"role": "user", "content": results})

        if screening.verdict:
            break

    if not screening.verdict:
        raise ScreeningFailed(f"No accepted verdict after {MAX_TURNS} turns.")

    return {
        "verdict": screening.verdict,
        "eligibility": screening.eligibility,
        "mode": "claude",
        "model": response.model,
    }
