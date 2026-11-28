import Link from 'next/link'
import {
  ArrowRight,
  BellRing,
  Building2,
  Camera,
  Check,
  DatabaseBackup,
  Import,
  Languages,
  Search,
  ShieldCheck,
  UserX,
  Users,
  WifiOff,
} from 'lucide-react'
import { Header, Footer } from '@/components/chrome'
import { JsonLd } from '@/components/json-ld'
import { Eyebrow, PhoneFrame, SectionHeading, StoreButtons, buttonStyles } from '@/components/ui'
import peopleScreen from '@/assets/screens/people.webp'
import personScreen from '@/assets/screens/person.webp'
import searchScreen from '@/assets/screens/search.webp'
import settingsScreen from '@/assets/screens/settings.webp'
import { APP_NAME, APP_STORE_URL, APP_TAGLINE, SITE_DESCRIPTION, SITE_URL, SUPPORT_EMAIL } from '@/lib/site'

// Only facts shown on this page; no price/currency or ratings (not on the site).
const structuredData = {
  '@context': 'https://schema.org',
  '@graph': [
    { '@type': 'WebSite', name: APP_NAME, url: `${SITE_URL}/`, inLanguage: 'en' },
    {
      '@type': 'MobileApplication',
      name: APP_NAME,
      description: SITE_DESCRIPTION,
      url: `${SITE_URL}/`,
      image: `${SITE_URL}/og.png`,
      operatingSystem: 'iOS, Android',
      applicationCategory: 'LifestyleApplication',
      ...(APP_STORE_URL ? { installUrl: APP_STORE_URL } : {}),
    },
  ],
}

const features = [
  {
    icon: Users,
    title: 'A profile for every neighbor',
    body: 'Name, photo, apartment, and any detail you want to remember — all in one tidy place.',
  },
  {
    icon: Building2,
    title: 'Organized by building',
    body: 'Organize residents by building, entrance, floor and apartment so you remember who lives where.',
  },
  {
    icon: Import,
    title: 'Import from contacts',
    body: 'Pull a name and number from your contacts to pre-fill a profile — only when you choose to.',
  },
  {
    icon: Camera,
    title: 'Add a photo',
    body: 'Attach a locally stored photo so names and faces finally click. Include it in a backup when you choose.',
  },
]

const privacyPoints = [
  { icon: UserX, title: 'No account, no sign-up', body: 'Open the app and start. There is nothing to register.' },
  { icon: ShieldCheck, title: 'On your device', body: 'Your neighbor data lives on your device, not on our servers.' },
  { icon: DatabaseBackup, title: 'Backups you control', body: 'Export a backup through your device’s sharing options when you choose.' },
]

const teaserFaqs = [
  'Where is my data stored?',
  'What is free and what does Premium unlock?',
  'How do I back up or move my directory?',
]

function Hero() {
  return (
    <section className="relative overflow-hidden">
      <div
        aria-hidden
        className="pointer-events-none absolute -top-40 right-[-10%] h-[36rem] w-[36rem] rounded-full bg-primary/15 blur-3xl"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute bottom-[-12rem] left-[-8rem] h-[26rem] w-[26rem] rounded-full bg-sage/10 blur-3xl"
      />
      <div className="relative mx-auto grid max-w-6xl items-center gap-14 px-5 pb-20 pt-14 lg:grid-cols-[1.05fr_1fr] lg:pb-28 lg:pt-20">
        <div className="text-center lg:text-left">
          <Eyebrow tone="sage">
            <ShieldCheck size={15} aria-hidden />
            Private by design — no account required
          </Eyebrow>
          <h1 className="mt-6 text-5xl font-extrabold leading-[1.05] sm:text-6xl lg:text-7xl">{APP_TAGLINE}</h1>
          <p className="mx-auto mt-6 max-w-xl text-lg leading-relaxed text-muted-foreground lg:mx-0">
            {APP_NAME} helps you keep track of the people around you — names, faces, units, and the little details —
            so your neighborhood always feels familiar.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3 lg:justify-start">
            <StoreButtons />
            <Link href="/support/" className={buttonStyles.secondary}>
              Get Support
            </Link>
          </div>
          <ul className="mt-8 flex flex-wrap justify-center gap-x-6 gap-y-2 text-sm text-muted-foreground lg:justify-start">
            <li className="flex items-center gap-2">
              <Check size={16} className="text-sage" aria-hidden /> Built for iOS and Android
            </li>
            <li className="flex items-center gap-2">
              <Languages size={16} className="text-sage" aria-hidden /> English and Serbian interface
            </li>
            <li className="flex items-center gap-2">
              <WifiOff size={16} className="text-sage" aria-hidden /> Works offline
            </li>
          </ul>
        </div>

        <div className="relative mx-auto flex w-full max-w-md justify-center pl-[7%] lg:max-w-none">
          <PhoneFrame
            src={peopleScreen}
            alt="The People screen of the app: a list of neighbors with initials, nicknames and apartments."
            priority
            className="w-[58%] max-w-[300px] -rotate-3"
          />
          <PhoneFrame
            src={personScreen}
            alt="A neighbor's profile in the app: name, nickname, a note and their apartment."
            priority
            className="-ml-[14%] mt-14 w-[58%] max-w-[300px] rotate-3"
          />
        </div>
      </div>
    </section>
  )
}

function Features() {
  return (
    <section className="border-y border-border bg-surface/60">
      <div className="mx-auto max-w-6xl px-5 py-20 lg:py-24">
        <SectionHeading eyebrow="Features" title="Remember names, faces and apartments" center />

        <div className="mt-14 grid gap-5 lg:grid-cols-3">
          <article className="flex flex-col overflow-hidden rounded-3xl border border-border bg-background shadow-soft lg:row-span-2">
            <div className="p-7">
              <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-primary-soft text-primary-strong">
                <Search size={20} aria-hidden />
              </span>
              <h3 className="mt-5 text-xl font-bold">Find anyone in seconds</h3>
              <p className="mt-2 text-muted-foreground">
                Search people by name or nickname, and buildings by name or address.
              </p>
            </div>
            <div className="mt-auto flex max-h-[24rem] justify-center overflow-hidden bg-linear-to-b from-transparent to-primary-soft/70 px-10 pt-4 lg:max-h-none">
              <PhoneFrame
                src={searchScreen}
                alt="Searching for “an” in the app finds Ana Kovač and Yuki Tanaka with their apartments."
                className="w-full max-w-[250px] translate-y-10 rounded-b-none"
              />
            </div>
          </article>

          {features.map((f) => (
            <article key={f.title} className="rounded-3xl border border-border bg-background p-7 shadow-soft">
              <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-primary-soft text-primary-strong">
                <f.icon size={20} aria-hidden />
              </span>
              <h3 className="mt-5 text-lg font-bold">{f.title}</h3>
              <p className="mt-2 text-muted-foreground">{f.body}</p>
            </article>
          ))}

          <article className="grid overflow-hidden rounded-3xl border border-border bg-background shadow-soft sm:grid-cols-[1fr_auto] lg:col-span-3">
            <div className="p-7 sm:p-9">
              <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-sage-soft text-sage">
                <BellRing size={20} aria-hidden />
              </span>
              <h3 className="mt-5 text-xl font-bold">Birthday reminders</h3>
              <p className="mt-2 max-w-lg text-muted-foreground">
                Add birthdays and enable local notifications to remember a neighbor’s special day, without a push
                server.
              </p>
            </div>
            <div className="hidden justify-center bg-linear-to-l from-sage-soft to-transparent px-12 pt-8 sm:flex">
              <PhoneFrame
                src={settingsScreen}
                alt="The app's Settings: Premium status, birthday notifications with a reminder time, and backup options."
                className="w-[220px] translate-y-6 rounded-b-none"
              />
            </div>
          </article>
        </div>
      </div>
    </section>
  )
}

function Privacy() {
  return (
    <section className="mx-auto max-w-6xl px-5 py-20 lg:py-24">
      <div className="overflow-hidden rounded-[2rem] bg-sage-soft px-7 py-12 sm:px-12 lg:px-16">
        <SectionHeading eyebrow={<span className="text-sage">Privacy</span>} title="Private by design">
          No account, no sign-up. Your neighbor data lives on your device, not on our servers.
        </SectionHeading>
        <div className="mt-10 grid gap-6 sm:grid-cols-3">
          {privacyPoints.map((p) => (
            <div key={p.title}>
              <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-background text-sage shadow-soft">
                <p.icon size={20} aria-hidden />
              </span>
              <h3 className="mt-4 font-bold">{p.title}</h3>
              <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">{p.body}</p>
            </div>
          ))}
        </div>
        <p className="mt-10 max-w-3xl text-sm leading-relaxed text-muted-foreground">
          System backups may also include app data according to your settings. RevenueCat checks Premium access at
          startup and handles purchases and restores with the stores; it does not receive your resident profiles.{' '}
          <Link href="/privacy/" className="font-semibold text-sage underline underline-offset-4">
            Read the Privacy Policy
          </Link>
        </p>
      </div>
    </section>
  )
}

function Pricing() {
  return (
    <section className="mx-auto max-w-6xl px-5 pb-20 lg:pb-24">
      <SectionHeading eyebrow="Pricing" title="Start with your own building" center>
        Free for one building and up to 15 residents. A one-time Premium Unlock adds unlimited buildings and residents,
        with no subscription.
      </SectionHeading>
      <div className="mx-auto mt-12 grid max-w-4xl gap-5 md:grid-cols-2">
        <div className="rounded-3xl border border-border bg-surface p-8 shadow-soft">
          <h3 className="text-xl font-bold">Free</h3>
          <p className="mt-1 text-sm text-muted-foreground">Everything you need for one building.</p>
          <ul className="mt-6 space-y-3 text-sm">
            {['One building', 'Up to 15 residents', 'Birthday reminders', 'Backup & Restore'].map((item) => (
              <li key={item} className="flex items-center gap-3">
                <Check size={18} className="shrink-0 text-sage" aria-hidden />
                {item}
              </li>
            ))}
          </ul>
        </div>
        <div className="relative rounded-3xl border-2 border-primary bg-surface p-8 shadow-lift">
          <span className="absolute -top-3 left-8 rounded-full bg-primary px-3 py-1 text-xs font-bold text-primary-foreground">
            One-time purchase
          </span>
          <h3 className="text-xl font-bold">Premium Unlock</h3>
          <p className="mt-1 text-sm text-muted-foreground">No subscription or automatic renewal.</p>
          <ul className="mt-6 space-y-3 text-sm">
            {['Unlimited buildings', 'Unlimited residents', 'Restore Purchases on the paywall and in Settings'].map(
              (item) => (
                <li key={item} className="flex items-center gap-3">
                  <Check size={18} className="shrink-0 text-primary" aria-hidden />
                  {item}
                </li>
              ),
            )}
          </ul>
        </div>
      </div>
      <p className="mx-auto mt-6 max-w-2xl text-center text-sm text-muted-foreground">
        Your local directory works offline; purchases and restores need internet.
      </p>
    </section>
  )
}

function SupportTeaser() {
  return (
    <section className="border-t border-border bg-surface/60">
      <div className="mx-auto grid max-w-6xl gap-12 px-5 py-20 lg:grid-cols-2 lg:py-24">
        <div>
          <SectionHeading eyebrow="Support" title="Need a hand?">
            We&apos;re a small team and we read every message. Questions, feedback, or trouble with the app — reach out
            anytime.
          </SectionHeading>
          <div className="mt-8 flex flex-wrap gap-3">
            <a href={`mailto:${SUPPORT_EMAIL}`} className={buttonStyles.primary}>
              Email {SUPPORT_EMAIL}
            </a>
          </div>
        </div>
        <div className="rounded-3xl border border-border bg-background p-3 shadow-soft">
          <p className="px-4 pb-2 pt-3 text-sm font-semibold text-muted-foreground">Common questions</p>
          <ul>
            {teaserFaqs.map((q) => (
              <li key={q}>
                <Link
                  href="/support/"
                  className="flex items-center justify-between gap-4 rounded-2xl px-4 py-4 font-semibold transition hover:bg-primary-soft hover:text-primary-strong"
                >
                  {q}
                  <ArrowRight size={18} className="shrink-0" aria-hidden />
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  )
}

export default function HomePage() {
  return (
    <>
      <JsonLd data={structuredData} />
      <Header />
      <main>
        <Hero />
        <Features />
        <Privacy />
        <Pricing />
        <SupportTeaser />
      </main>
      <Footer />
    </>
  )
}
