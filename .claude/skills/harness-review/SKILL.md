---
name: harness-review
description: Inferential quality review of the current change (or a module) by a fresh-context reviewer — intent fit, modularity and duplication, test quality, data handling and security — against this project's own criteria. Use before a PR, after a large change, or periodically on a module to catch drift.
argument-hint: "[diff (default) | module <path>]"
---

# Inferential review (LLM-as-judge sensor)

Computational sensors (`/harness-check`) run first; this review covers what they cannot see.
It is slower and non-deterministic: treat findings as leads to verify, not verdicts.

## 1. Gather the material

- Mode `diff` (default): `git diff HEAD` plus untracked files (`git ls-files --others --exclude-standard`);
  the task/acceptance criteria from the conversation or the linked issue/plan.
- Mode `module <path>`: the files under that path and their direct importers.
- Run `python3 .harness/sensors.py run` first; include its report so the reviewer does not repeat it.

## 2. Dispatch a reviewer with fresh context

Use the Agent tool (general-purpose type, or whatever reviewer type exists in this session — check the
list; do not assume one). Give it the material and these criteria, and ask for findings only:

PROJECT CRITERIA:
- This is the public support, privacy-policy and terms site for the Remember the Neighbor app, linked from
  App Store Connect and Google Play. Every factual claim (what data is stored where, what RevenueCat
  receives, permissions, Premium being a one-time unlock with a free limit of one building / 15 residents,
  no subscription, no analytics/ads) must stay consistent across app/page.tsx, app/support/page.tsx,
  app/privacy/page.tsx, app/terms/page.tsx and the page metadata — flag any contradiction or any claim
  the change added without a source from the user.
- Facts that exist in lib/site.ts (support email, store URLs, site URL, dates) are imported, never copied.
- The privacy/terms "Last updated" date (LAST_UPDATED / CONTENT_UPDATED) moves when policy meaning changes.
- Static export on GitHub Pages under basePath /remember-the-neighbor-support: internal links via next/link,
  no server-only features (dynamic route handlers, cookies/headers, middleware, image optimisation).
- New public pages: metadata with title, description, canonical and openGraph like the existing pages,
  and an entry in app/sitemap.ts.
- Plain, user-facing English; no marketing claims the app cannot back (e.g. "secure", "encrypted",
  "GDPR compliant") unless the user supplied them.
- Accessibility: semantic headings in order, link text that makes sense on its own, sufficient contrast
  with the existing Tailwind tokens in app/globals.css.

GENERAL CRITERIA:
1. Intent: does the change do what was asked — no more (unrequested features), no less? Any misread requirement?
2. Modularity: the same change needed in several places; near-duplicate code (semantic duplication);
   logic in the wrong layer; responsibilities leaking across modules; parameters threaded through many levels.
3. Tests: this repo has no unit tests; behaviour is checked by the build and the built-site sensors. Say if the change adds logic that would deserve a test.
4. Robustness: error paths, null/empty inputs, concurrency, resource cleanup, silent fallbacks that hide failures.
5. Security & data: injection, authorization checks on new endpoints/actions, secrets, personal data exposure.
6. Over-engineering: abstractions with one use, configuration nobody needs, brute-force fixes.

Output format per finding: `path:line — [category] [high|medium|low confidence] finding — suggested fix`.
Say "no findings" for a category rather than inventing one.

## 3. Use the result

- Verify each finding yourself against the code before acting; drop the ones that do not hold.
- For high-stakes changes run the review a second time (results vary between runs) and merge.
- Fix confirmed issues, then re-run `/harness-check`.
- Recurring findings are harness gaps: propose a computational sensor (lint rule, import rule,
  architecture test) or a guide line so the same issue is caught earlier next time.
