---
name: harness-check
description: Run this project's quality sensors (lint, types, tests, architecture rules, SonarQube, mutation, performance) and fix what they report. Use before finishing a task, before committing, before a PR, or when asked to check, verify or validate the code.
argument-hint: "[turn|commit|slow] [--sensor ID]"
---

# Run the harness sensors

The sensors live in `.harness/` (configuration `.harness/sensors.json`, overview `.harness/README.md`).

1. Pick the tier from the argument (default `turn`):
   - `turn` — changed files: types, lint, site constants (`lib/site.ts`), static export build, built-site links/titles/canonicals/sitemap, policy date, suppressions. This project has no unit tests.
   - `commit` — everything in turn plus vulnerable npm dependencies (when package files changed) and gitleaks on staged files.
   - `slow` — everything plus SonarQube on the shared local server (~3 min; start it with `python3 .harness/sonar.py up`).
2. Run `python3 .harness/sensors.py run --tier <tier>` (add `--sensor <id>` to re-run one sensor).
3. For each **FAILED** sensor: read the findings and the `→` guidance, fix the cause in the code, re-run
   that sensor only. Full output of a sensor is in the log path it prints.
4. For **COULD NOT CHECK**: find out why (tool missing, service not running, timeout). Fix it if it is in
   scope (e.g. `python3 .harness/sonar.py up`); otherwise report it — never count it as passed.
5. For **WARNING**: read it; justified suppressions and protected-config changes must be mentioned in your answer.
   Code-metric findings (complexity, size, parameters, nesting, coupling, duplication) block only when
   your change made a function/class new over the limit or worse than before — reduce it (the `→` line
   says how), do not just move code around to dodge the counter.
   Metrics of the files you touched: `python3 .harness/sonar.py measures --changed`.
6. Repeat until nothing blocking remains or you hit something you should not change alone.

Rules:
- Do not silence findings (disable comments, skipped tests, config edits, baseline updates) unless the
  user asked. If a finding is a false positive, keep the code, explain why in your answer.
- Pre-existing failures outside your change: do not fix unasked; report them as pre-existing.
- `python3 .harness/sensors.py baseline` and `python3 .harness/sonar.py baseline` change accepted debt —
  only with the user's explicit approval.
- Report: the tier run, what failed and what you changed, what could not be checked, and what the
  sensors cannot know (whether the behaviour matches the user's intent).
