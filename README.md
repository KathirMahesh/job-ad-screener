# Job ad screening agent

Reads a job ad, checks the hard rules first (visa and citizenship, security clearance, years of experience), then matches what the ad asks for against my real skills and says whether to apply.

It is built so that it cannot oversell me: the model reads the ad, but plain Python decides what is true about the candidate.

```
$ python -m job_screener examples/defence_tester.txt --offline

Decision: SKIP   [offline]

  BLOCKER  Role requires Australian citizenship or permanent residency.
           "Must be an Australian citizen and able to obtain and maintain a Basel..."
  BLOCKER  Role needs a security clearance, which requires citizenship.
```

## How it works

1. **Rules first.** `rules.py` scans the ad with plain regular expressions for citizenship, clearance, sponsorship and minimum-years requirements. A blocker is final, whatever the rest of the ad says.
2. **Claude tool-use loop.** `agent.py` gives Claude three tools, all plain Python functions in `tools.py`:
   - `check_eligibility` runs the rules above.
   - `match_skills` takes every skill the ad asks for and returns `have`, `learning` and `missing`, based on `profile.json` (aliases such as `csharp` → `C#` and `MSSQL` → `SQL Server` are handled).
   - `submit_verdict` ends the run with `apply`, `apply_with_gaps` or `skip`.
3. **Guardrails.** A verdict is rejected and sent back to the model if:
   - eligibility was never checked,
   - there is a blocker but the decision isn't `skip`,
   - it claims a skill that isn't in the profile, or one that `match_skills` never confirmed.

   Claude has to fix it and resubmit. The tests include a run where the model claims a skill it doesn't have and has to correct itself.
4. **Offline mode.** `--offline` runs the same rules and guardrails with a keyword scan in place of the model. It needs no API key and costs nothing.
5. **Chat mode.** `--chat` lets you paste ads one after another and ask follow-ups about the last verdict: `why` (the deciding lines from the ad), `gaps` (missing skills, split into ones you're already learning and ones you haven't started), `have`, `skills`. It runs offline.

## Run it

```bash
pip install -r requirements.txt
python -m job_screener examples/junior_dotnet.txt --offline   # no API call
python -m job_screener examples/junior_dotnet.txt             # uses Claude
python -m job_screener ad.txt --json                          # machine-readable output
python -m job_screener --chat                                 # paste ads one after another
```

Claude mode uses `claude-opus-5-5` through the Anthropic Python SDK. Sign in with `ant auth login`, or set `ANTHROPIC_API_KEY`.

Edit `job_screener/profile.json` to screen against a different profile.

## Tests

```bash
python -m unittest discover -s tests -t .
```

38 tests cover the rule patterns, skill aliases, every guardrail, offline mode on the example ads, chat mode conversations, and the agent loop against a scripted fake client (no network needed).

## Layout

```
job_screener/
  rules.py      hard eligibility rules
  profile.py    profile loading and skill aliases
  profile.json  the candidate
  tools.py      tool functions, tool schemas, guardrails
  agent.py      Claude tool-use loop
  offline.py    keyword-based offline mode
  chat.py       chat mode
  __main__.py   command line
tests/          unittest suite
examples/       sample job ads
```
