import { defineConfig, globalIgnores } from 'eslint/config'
import nextVitals from 'eslint-config-next/core-web-vitals'
import nextTs from 'eslint-config-next/typescript'

// `next lint` was removed in Next.js 16; ESLint runs directly (`npm run lint`).
export default defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    files: ['**/*.{ts,tsx,js,jsx,mjs}'],
    rules: {
      // Leftover debug output has no place on a static marketing/legal site.
      'no-console': 'error',
    },
  },
  globalIgnores([
    '.next/**',
    'out/**',
    'build/**',
    'next-env.d.ts',
    '.harness/**',
  ]),
])
