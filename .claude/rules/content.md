---
paths:
  - "app/**/*.tsx"
  - "components/**/*.tsx"
  - "lib/site.ts"
---
# Content conventions (no sensor checks these)

- The privacy policy, terms and support pages are linked from App Store Connect and Google Play and
  describe what the app does with data. Do not add, remove or soften a factual claim (storage,
  backups, permissions, RevenueCat processing, analytics/ads, children, deletion) unless the user
  gave you the new fact. When a claim changes, change it on every page that states it.
- Pricing facts must match everywhere: Premium is a one-time unlock, not a subscription; the free
  version allows one building and up to 15 residents. These numbers appear in `app/page.tsx`,
  `app/support/page.tsx` and `app/terms/page.tsx`.
- When the meaning of the privacy policy or terms changes, set both `LAST_UPDATED` and
  `CONTENT_UPDATED` in `lib/site.ts` to the same date (the `policy-date` sensor warns otherwise).
- The site is English-only for now, although the app UI is English and Serbian. Do not add other
  languages unless asked.
- Every page exports `metadata` with `title`, `description`, `alternates.canonical`
  (`${SITE_URL}/<route>/`, trailing slash) and `openGraph`, and is listed in `app/sitemap.ts`.
- Keep the README section "Content and publication state" in step with substantive content changes.
