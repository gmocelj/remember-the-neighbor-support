import type { Metadata } from 'next'
import Link from 'next/link'
import { DoorOpen } from 'lucide-react'
import { Header, Footer } from '@/components/chrome'
import { buttonStyles } from '@/components/ui'

// A 404 must not inherit the home page's canonical, or search engines treat it
// as a duplicate of the home page. `robots` overrides the layout's `index, follow`,
// which would otherwise sit next to the `noindex` Next.js adds to this page.
export const metadata: Metadata = {
  title: 'Page not found',
  alternates: { canonical: null },
  robots: { index: false, follow: true },
}

export default function NotFound() {
  return (
    <>
      <Header />
      <main className="mx-auto flex max-w-3xl flex-col items-center px-5 py-28 text-center">
        <span className="flex h-20 w-20 items-center justify-center rounded-[1.75rem] bg-primary-soft text-primary-strong shadow-soft">
          <DoorOpen size={36} aria-hidden />
        </span>
        <p className="mt-8 font-display text-sm font-bold tracking-widest text-primary uppercase">404</p>
        <h1 className="mt-2 text-4xl font-extrabold">Page not found</h1>
        <p className="mt-3 text-lg text-muted-foreground">
          The page you&apos;re looking for doesn&apos;t exist.
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link href="/" className={buttonStyles.primary}>
            Back home
          </Link>
          <Link href="/support/" className={buttonStyles.secondary}>
            Get Support
          </Link>
        </div>
      </main>
      <Footer />
    </>
  )
}
