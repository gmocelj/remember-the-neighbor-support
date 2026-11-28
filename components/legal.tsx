import type { ReactNode } from 'react'
import { CalendarDays } from 'lucide-react'
import { Header, Footer } from '@/components/chrome'
import { SUPPORT_EMAIL } from '@/lib/site'

export type TocItem = { id: string; title: string }

export function slugify(title: string): string {
  return title
    .toLowerCase()
    .replace(/[’']/g, '')
    .replace(/&/g, 'and')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
}

/** Shared frame for the privacy policy and terms: title band, sticky contents, reading column. */
export function LegalPage({
  title,
  lastUpdated,
  intro,
  toc,
  children,
}: {
  title: string
  lastUpdated: string
  intro: string
  toc: TocItem[]
  children: ReactNode
}) {
  return (
    <>
      <Header />
      <main>
        <div className="border-b border-border bg-surface/60">
          <div className="mx-auto max-w-6xl px-5 pb-12 pt-14">
            <p className="text-sm font-semibold tracking-wide text-primary uppercase">Legal</p>
            <h1 className="mt-3 text-4xl font-extrabold sm:text-5xl">{title}</h1>
            <p className="mt-4 max-w-2xl text-lg text-muted-foreground">{intro}</p>
            <p className="mt-6 inline-flex items-center gap-2 rounded-full border border-border bg-background px-3.5 py-1.5 text-sm text-muted-foreground">
              <CalendarDays size={15} aria-hidden />
              Last updated: {lastUpdated}
            </p>
          </div>
        </div>
        <div className="mx-auto grid max-w-6xl gap-12 px-5 py-14 lg:grid-cols-[15rem_1fr]">
          <nav aria-label="On this page" className="hidden lg:block">
            <div className="sticky top-24">
              <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">On this page</p>
              <ul className="mt-4 space-y-1 border-l border-border">
                {toc.map((item) => (
                  <li key={item.id}>
                    <a
                      href={`#${item.id}`}
                      className="-ml-px block border-l-2 border-transparent py-1.5 pl-4 text-sm text-muted-foreground transition hover:border-primary hover:text-foreground"
                    >
                      {item.title}
                    </a>
                  </li>
                ))}
              </ul>
              <div className="mt-8 rounded-2xl bg-primary-soft p-4 text-sm">
                <p className="font-semibold text-primary-strong">Questions?</p>
                <a href={`mailto:${SUPPORT_EMAIL}`} className="mt-1 block break-all text-muted-foreground hover:text-foreground">
                  {SUPPORT_EMAIL}
                </a>
              </div>
            </div>
          </nav>
          <article className="prose-legal">{children}</article>
        </div>
      </main>
      <Footer />
    </>
  )
}
