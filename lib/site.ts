// Single source of truth for site-wide constants.
// Update SITE_URL here if you move to a custom domain.

export const REPO_BASE_PATH =
  process.env.REPO_BASE_PATH ?? '/remember-the-neighbor-support'

export const SITE_URL =
  `https://gmocelj.github.io${REPO_BASE_PATH}`

export const APP_NAME = 'Remember the Neighbor'
export const APP_TAGLINE = 'Remember who lives where.'
export const SITE_DESCRIPTION =
  'A private neighbor directory for names, faces, apartments and birthday reminders. Local storage, no account, and backups you control.'
export const SUPPORT_EMAIL = 'support@trevvy.app'

// Public Apple bundle lookup verified 2 November 2026.
// Keep Play hidden until its public listing is verified.
export const APP_STORE_URL = 'https://apps.apple.com/app/id6770633784'
export const PLAY_STORE_URL = ''

// Social share preview (public/og.png, 1200×630, built from the app icon).
// Absolute URL on purpose: a relative og:image silently shows no preview, and
// metadataBase already contains the basePath, so Next would double it.
export const OG_IMAGE = {
  url: `${SITE_URL}/og.png`,
  width: 1200,
  height: 630,
  alt: `${APP_NAME} — ${APP_TAGLINE}`,
}

export const LAST_UPDATED = 'November 28, 2026'
export const CONTENT_UPDATED = '2026-11-28'
