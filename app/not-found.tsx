import type { Metadata } from 'next'
import Link from 'next/link'
import { Header, Footer } from '@/components/chrome'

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
        <p className="text-5xl font-extrabold text-primary">404</p>
        <h1 className="mt-4 text-2xl font-bold">Page not found</h1>
        <p className="mt-2 text-muted-foreground">
          The page you&apos;re looking for doesn&apos;t exist.
        </p>
        <Link
          href="/"
          className="mt-8 rounded-lg bg-primary px-6 py-3 font-semibold text-primary-foreground transition hover:opacity-90"
        >
          Back home
        </Link>
      </main>
      <Footer />
    </>
  )
}
