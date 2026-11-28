# Remember the Neighbor — support site

Static Next.js 16 export (App Router, Tailwind v4) deployed to GitHub Pages under the basePath
`/remember-the-neighbor-support`. Pages: landing (`app/page.tsx`), support/FAQ, privacy policy,
terms. Site-wide constants (support email, store URLs, site URL, "last updated" dates) live in
`lib/site.ts`. See `README.md` for deploy and content-state notes; content rules are in
`.claude/rules/content.md`.

Commands (npm): `npm run dev`, `npm run lint`, `npm run typecheck`, `npm run build` (→ `out/`).

## Quality harness

This repo has deterministic quality sensors in `.harness/` (details: `.harness/README.md`).

- After each file edit a hook lints that file and checks it for copied site constants and raw
  internal links; findings appear right after the edit. Fix them before moving on.
- Before you finish, a Stop hook runs the turn-tier sensors on changed files: ESLint, TypeScript,
  site constants, the static export build, and checks on the built `out/` (links resolve under
  basePath, `rel=noopener`, unique `<title>`, description length, canonical, absolute `og:image`,
  valid JSON-LD, robots meta and robots.txt, sitemap = routes), plus a warning when the
  privacy/terms text changed without its "last updated" date. Run them yourself first:
  `python3 .harness/sensors.py run` (add `--tier commit` before committing, `--tier slow` for SonarQube).
- Never make a sensor green by weakening it: no new `eslint-disable` / `@ts-ignore` without a reason
  on the same line (`// eslint-disable-next-line <rule> -- <reason>`), no edits to
  `eslint.config.mjs`, `tsconfig.json`, `next.config.mjs` or `.harness/` unless the user asked, no
  deleting links or pages to make a check pass. If you believe a finding is wrong, say so in your answer.
- "Could not check" is not a pass: if a sensor could not run, say which and why.
- There are no unit tests; the sensors cannot tell whether a privacy or pricing claim is true.
  Check the result against the user's request and say what you could not verify.
- Deeper review before a PR: `/harness-review`.
