# Quality harness

Guides and sensors that give coding agents (and humans) fast feedback on whether a change is
good. Set up by the `agent-feedback-sensors-setup` skill on 2026-11-28; re-run it in audit mode to review or extend.

## What runs when

| Tier | Trigger | Sensors |
|---|---|---|
| edit | after every agent file edit (Claude Code PostToolUse hook), ~1–4 s | `web-lint`, `site-source` |
| turn | before the agent finishes (Stop hook) · `python3 .harness/sensors.py run`, ~8–35 s | `suppressions`, `protected-config` (warn), `web-lint`, `web-types`, `site-source`, `policy-date` (warn), `web-build`, `site-output` |
| commit | git pre-commit · `python3 .harness/sensors.py run --tier commit`, ~6–10 s | turn + `deps-audit` (only when package files change), `secrets` |
| slow | on demand / before PR · `python3 .harness/sensors.py run --tier slow` · `/harness-check slow`, ~3–7 min | commit + `sonar` |
| review | `/harness-review` (inferential, fresh-context reviewer) | — |

Local services: SonarQube at http://localhost:9000 (shared per machine, `python3 .harness/sonar.py up|down|status`), project key `remember-the-neighbor-support-web`, profile "Harness way" (parent Sonar agentic AI).

Site-specific checks live in `tools/site_check.py` (`source`, `dates`, `output` modes; standard library only).

**Setup per clone:** the git hook is enabled with `git config core.hooksPath .harness/hooks` (local git config — every clone runs it once).

## Commands

```bash
python3 .harness/sensors.py list                 # configured sensors
python3 .harness/sensors.py run [--tier T]       # run; --sensor ID for one; --scope all for everything
python3 .harness/sensors.py changed              # what counts as changed
python3 .harness/sensors.py baseline             # accept current counts as debt (needs human approval)
python3 .harness/sensors.py report --days 30     # which sensors fire, never fire, are slow or noisy
```

Escape hatches: `HARNESS_DISABLE=1` disables all hooks; `git commit --no-verify` skips pre-commit.

## Files

- `sensors.json` — the sensors (one entry each; fields documented in `sensors.example.json`).
- `baseline.json` — accepted debt for ratchet sensors. Changing it needs human approval.
- `hooks/` — Claude Code hooks (`post_edit.py`, `stop.py`, `guard.py`) and the git `pre-commit`.
- `formatters/`, `tools/`, `perf/` — agent-oriented output formatters, helpers, performance scripts.
- `state/` — history, last logs, fingerprints, Sonar scanner work dir (gitignored).

## Decisions

- Date: 2026-11-28. Scope: team, committed (`.harness/`, `.claude/settings.json`, `CLAUDE.md`, `.claude/rules/content.md`, harness skills).
- Feedback: PostToolUse (edit), Stop (turn), git pre-commit via `core.hooksPath`. No SubagentStop.
- Guard: `ask` — a human usually works alongside the agent.
- Legacy policy: strict — ESLint, tsc, site checks and Sonar all measured 0 findings at setup (`--max-warnings 0`). Sonar baseline recorded (0 items).
- Installed (dev deps): `eslint@^9` (v10 not used: eslint-config-next plugins did not yet support it), `eslint-config-next` pinned to the `next` version. `npm run lint` changed from `next lint` (removed in Next 16) to `eslint .`.
- Upgraded on the user's decision: `next` 16.1.6 → 16.4.6 and `npm audit fix` (26 high/critical advisories → 0). Rendered text of all pages verified unchanged.
- Fixed on the user's decision: hard-coded support email in `app/privacy/page.tsx` now uses `SUPPORT_EMAIL`.
- `impl` plugin's `check_tests.py` Stop hook disabled for this repo (`.claude/check-tests.json`): the site has no unit tests; behaviour is covered by the build and `site-output`.
- SonarQube: added to the existing shared local server, slow tier only; changed-lines coverage message off (no tests by decision).
- npm audit: commit tier, only new high/critical block; never baseline advisories without the user.
- Not covered / known gaps: truth of privacy/pricing claims (human); visual/accessibility checks (no E2E/Lighthouse); external links are not fetched; no unit tests; `site/missing-title` rule never fired in a canary (layout supplies a default title) — unverified; ESLint's `react/jsx-no-target-blank` and `@next/next/no-html-link-for-pages` do not fire in this App Router setup — `site-source`/`site-output` cover those cases.
- 2026-11-28: SEO checks added to `site-output` (description length, unique titles, absolute og:image that exists, valid JSON-LD, no keywords meta, robots meta on public/404 pages, robots.txt not blocking /_next/) after fixing them on the site; each rule verified with a canary.
