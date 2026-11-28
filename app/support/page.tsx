import type { Metadata } from 'next'
import { Header, Footer } from '@/components/chrome'
import { ChevronDown, LifeBuoy, Mail } from 'lucide-react'
import { JsonLd } from '@/components/json-ld'
import { buttonStyles } from '@/components/ui'
import { APP_NAME, OG_IMAGE, SUPPORT_EMAIL, SITE_URL } from '@/lib/site'

export const metadata: Metadata = {
  title: 'Support',
  description: `Help with ${APP_NAME}: local backups, birthday reminders, Premium restore and purchase-data deletion, plus answers to common questions.`,
  alternates: { canonical: `${SITE_URL}/support/` },
  openGraph: {
    title: `Support | ${APP_NAME}`,
    description: 'Answers about the private directory, local backups, birthday reminders and one-time Premium.',
    url: `${SITE_URL}/support/`,
    type: 'website',
    images: [OG_IMAGE],
  },
}

const faqs = [
  {
    "q": "Where is my data stored?",
    "a": "Your resident profiles, photos, notes, relationships and birthdays are stored locally. There is no account or directory server. You control exported backups; system backups may include app files according to device settings. RevenueCat and the stores process purchase information separately."
  },
  {
    "q": "Why does the app ask for contacts access?",
    "a": "Only when you choose to import a selected name and phone number into an editable resident profile. The app does not upload the imported details to us or RevenueCat. Those details can be included in a backup that you choose to export."
  },
  {
    "q": "Why does it ask for camera and photo access?",
    "a": "So you can attach a photo to a resident profile when you choose. The photo is stored locally and can be included in your exports or system device backups."
  },
  {
    "q": "How do birthday reminders work?",
    "a": "Add a person’s birthday and allow notifications to receive local birthday reminders. They work without a remote server or internet connection. The app does not schedule general tasks or borrowed-item reminders."
  },
  {
    "q": "How do I back up or move my directory?",
    "a": "Use Backup & Restore to export your directory and photos to a file, then import it on the other device. You choose how to save or transfer the file. There is no automatic app-managed synchronization; manage system backups separately in device settings."
  },
  {
    "q": "What is free and what does Premium unlock?",
    "a": "The free version supports one building and up to 15 residents. A single Premium Unlock purchase adds unlimited buildings and residents, with no subscription. The directory works offline. Purchases and restores require internet; RevenueCat checks Premium access at startup and during those flows."
  },
  {
    "q": "How do I restore Premium?",
    "a": "Use Restore Purchases on the paywall or in Settings with the same app-store account that made the purchase. Your local directory and exported backups are separate from Premium purchase records."
  },
  {
    "q": "How do I delete my data?",
    "a": "Delete entries in the app and manage exports or system backups separately. Uninstalling removes the app’s local files, not previously exported copies or store purchase records. Email support for a RevenueCat deletion request. Include a support ID from Settings when available, or a relevant store transaction identifier; do not send your directory, backup archive, card details or password."
  },
  {
    "q": "Which languages are available?",
    "a": "The app interface is available in English and Serbian. This support site is in English."
  }
]

// Generated from the same `faqs` array the page renders, so markup and visible text cannot drift.
const faqStructuredData = {
  '@context': 'https://schema.org',
  '@type': 'FAQPage',
  mainEntity: faqs.map((f) => ({
    '@type': 'Question',
    name: f.q,
    acceptedAnswer: { '@type': 'Answer', text: f.a },
  })),
}

export default function SupportPage() {
  return (
    <>
      <JsonLd data={faqStructuredData} />
      <Header />
      <main>
        <div className="border-b border-border bg-surface/60">
          <div className="mx-auto grid max-w-6xl items-end gap-10 px-5 pb-14 pt-14 lg:grid-cols-[1fr_auto]">
            <div>
              <p className="text-sm font-semibold tracking-wide text-primary uppercase">Help center</p>
              <h1 className="mt-3 text-4xl font-extrabold sm:text-5xl">Support</h1>
              <p className="mt-4 max-w-2xl text-lg leading-relaxed text-muted-foreground">
                Have a question or running into trouble? Email us at{' '}
                <a
                  href={`mailto:${SUPPORT_EMAIL}`}
                  className="font-semibold text-primary underline underline-offset-4 hover:text-primary-strong"
                >
                  {SUPPORT_EMAIL}
                </a>{' '}
                and we&apos;ll get back to you. We typically reply within a couple of
                business days.
              </p>
            </div>
            <a
              href={`mailto:${SUPPORT_EMAIL}`}
              className="flex items-center gap-4 rounded-3xl border border-border bg-background p-5 shadow-soft transition hover:border-primary"
            >
              <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary-soft text-primary-strong">
                <Mail size={22} aria-hidden />
              </span>
              <span>
                <span className="block text-sm text-muted-foreground">Email support</span>
                <span className="block font-semibold">{SUPPORT_EMAIL}</span>
              </span>
            </a>
          </div>
        </div>

        <div className="mx-auto max-w-3xl px-5 py-16">
          <h2 className="text-2xl font-bold sm:text-3xl">Frequently asked questions</h2>
          <div className="mt-8 space-y-3">
            {faqs.map((f) => (
              <details
                key={f.q}
                className="group rounded-2xl border border-border bg-surface shadow-soft transition open:border-primary/40"
              >
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 rounded-2xl p-5 font-semibold">
                  {f.q}
                  <ChevronDown size={20} className="faq-chevron shrink-0 text-muted-foreground transition" aria-hidden />
                </summary>
                <p className="px-5 pb-5 leading-relaxed text-muted-foreground">
                  {f.a}
                </p>
              </details>
            ))}
          </div>

          <div className="mt-14 flex flex-col items-center gap-4 rounded-3xl bg-primary-soft p-8 text-center">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-background text-primary-strong shadow-soft">
              <LifeBuoy size={22} aria-hidden />
            </span>
            <p className="text-lg font-semibold">Still stuck?</p>
            <a href={`mailto:${SUPPORT_EMAIL}`} className={buttonStyles.primary}>
              Contact Support
            </a>
          </div>
        </div>
      </main>
      <Footer />
    </>
  )
}
