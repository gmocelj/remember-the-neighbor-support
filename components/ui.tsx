import Image, { type StaticImageData } from 'next/image'
import type { ReactNode } from 'react'
import { ArrowRight } from 'lucide-react'
import { APP_STORE_URL, PLAY_STORE_URL } from '@/lib/site'

/** A real app screenshot inside a phone outline. */
export function PhoneFrame({
  src,
  alt,
  className = '',
  priority = false,
}: {
  src: StaticImageData
  alt: string
  className?: string
  priority?: boolean
}) {
  return (
    <div
      className={`relative rounded-[2.6rem] border border-border-strong/70 bg-surface p-2 shadow-lift ${className}`}
    >
      <div className="overflow-hidden rounded-[2.1rem] border border-border">
        <Image src={src} alt={alt} priority={priority} sizes="(min-width: 1024px) 300px, 60vw" className="h-auto w-full" />
      </div>
    </div>
  )
}

export function Eyebrow({ children, tone = 'primary' }: { children: ReactNode; tone?: 'primary' | 'sage' }) {
  const colors = tone === 'sage' ? 'bg-sage-soft text-sage' : 'bg-primary-soft text-primary-strong'
  return (
    <span className={`inline-flex items-center gap-2 rounded-full px-3.5 py-1.5 text-sm font-semibold ${colors}`}>
      {children}
    </span>
  )
}

export function SectionHeading({
  eyebrow,
  title,
  children,
  center = false,
}: {
  eyebrow?: ReactNode
  title: ReactNode
  children?: ReactNode
  center?: boolean
}) {
  return (
    <div className={center ? 'mx-auto max-w-2xl text-center' : 'max-w-2xl'}>
      {eyebrow && <p className="text-sm font-semibold tracking-wide text-primary uppercase">{eyebrow}</p>}
      <h2 className="mt-3 text-3xl font-bold sm:text-4xl">{title}</h2>
      {children && <p className="mt-4 text-lg leading-relaxed text-muted-foreground">{children}</p>}
    </div>
  )
}

const primaryButton =
  'inline-flex items-center justify-center gap-2 rounded-full bg-primary px-6 py-3 font-semibold text-primary-foreground shadow-soft transition hover:bg-primary-strong'
const secondaryButton =
  'inline-flex items-center justify-center gap-2 rounded-full border border-border-strong/70 bg-surface px-6 py-3 font-semibold transition hover:border-primary hover:text-primary'

export const buttonStyles = { primary: primaryButton, secondary: secondaryButton }

/** Store download buttons; a store without a verified public URL is not shown. */
export function StoreButtons() {
  return (
    <>
      {APP_STORE_URL && (
        <a href={APP_STORE_URL} className={primaryButton}>
          Download on the App Store
          <ArrowRight size={18} aria-hidden />
        </a>
      )}
      {PLAY_STORE_URL && (
        <a href={PLAY_STORE_URL} className={primaryButton}>
          Get it on Google Play
        </a>
      )}
    </>
  )
}
