import Image from 'next/image'
import Link from 'next/link'
import appIcon from '@/assets/brand/app-icon.png'
import { NavLink } from '@/components/nav-link'
import { APP_NAME, APP_STORE_URL, APP_TAGLINE, SUPPORT_EMAIL } from '@/lib/site'

function Brand() {
  return (
    <Link href="/" className="flex items-center gap-2.5 font-display text-[1.05rem] font-bold tracking-tight">
      <Image src={appIcon} alt="" width={36} height={36} className="rounded-[0.7rem] shadow-soft" priority />
      <span>{APP_NAME}</span>
    </Link>
  )
}

export function Header() {
  return (
    <header className="sticky top-0 z-40 w-full border-b border-border/70 bg-background/80 backdrop-blur-lg">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-5 py-3">
        <Brand />
        <nav aria-label="Main navigation" className="flex items-center gap-1">
          <NavLink href="/support/">Support</NavLink>
          <NavLink href="/privacy/">Privacy</NavLink>
          <NavLink href="/terms/">Terms</NavLink>
          {APP_STORE_URL && (
            <a
              href={APP_STORE_URL}
              className="ml-2 hidden rounded-full bg-primary px-4 py-1.5 text-sm font-semibold text-primary-foreground transition hover:bg-primary-strong sm:inline-flex"
            >
              Get the app
            </a>
          )}
        </nav>
      </div>
    </header>
  )
}

export function Footer() {
  return (
    <footer className="border-t border-border bg-surface/60">
      <div className="mx-auto grid max-w-6xl gap-10 px-5 py-12 sm:grid-cols-[1.5fr_1fr_1fr]">
        <div>
          <Brand />
          <p className="mt-3 max-w-xs text-sm text-muted-foreground">{APP_TAGLINE}</p>
        </div>
        <div>
          <h2 className="text-sm font-semibold">Help</h2>
          <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
            <li>
              <Link href="/support/" className="hover:text-foreground">
                Support &amp; FAQ
              </Link>
            </li>
            <li>
              <a href={`mailto:${SUPPORT_EMAIL}`} className="hover:text-foreground">
                {SUPPORT_EMAIL}
              </a>
            </li>
          </ul>
        </div>
        <div>
          <h2 className="text-sm font-semibold">Legal</h2>
          <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
            <li>
              <Link href="/privacy/" className="hover:text-foreground">
                Privacy Policy
              </Link>
            </li>
            <li>
              <Link href="/terms/" className="hover:text-foreground">
                Terms of Use
              </Link>
            </li>
          </ul>
        </div>
      </div>
      <div className="border-t border-border">
        <p className="mx-auto max-w-6xl px-5 py-5 text-xs text-muted-foreground">
          © {new Date().getFullYear()} {APP_NAME}. All rights reserved.
        </p>
      </div>
    </footer>
  )
}
