import type { Metadata } from 'next'
import { LegalPage, type TocItem } from '@/components/legal'
import { APP_NAME, OG_IMAGE, SUPPORT_EMAIL, LAST_UPDATED, SITE_URL } from '@/lib/site'

export const metadata: Metadata = {
  title: 'Terms of Use',
  description: `Terms for ${APP_NAME}, including your local directory, backups and the one-time Premium Unlock. No subscription or automatic renewal.`,
  alternates: { canonical: `${SITE_URL}/terms/` },
  openGraph: {
    title: `Terms of Use | ${APP_NAME}`,
    description: 'Terms for the private resident directory and one-time Premium Unlock.',
    url: `${SITE_URL}/terms/`,
    type: 'website',
    images: [OG_IMAGE],
  },
}

const toc: TocItem[] = [
  { id: 'acceptance-of-terms', title: 'Acceptance of terms' },
  { id: 'license', title: 'License' },
  { id: 'your-content-and-responsibilities', title: 'Your content and responsibilities' },
  { id: 'in-app-purchases', title: 'In-app purchases' },
  { id: 'disclaimer-of-warranties', title: 'Disclaimer of warranties' },
  { id: 'limitation-of-liability', title: 'Limitation of liability' },
  { id: 'changes', title: 'Changes' },
  { id: 'contact', title: 'Contact' },
]

export default function TermsPage() {
  return (
    <LegalPage
      title="Terms of Use"
      lastUpdated={LAST_UPDATED}
      intro="Terms for the private resident directory and one-time Premium Unlock."
      toc={toc}
    >
      <h2 id="acceptance-of-terms">Acceptance of terms</h2>
      <p>
        By downloading, installing, or using {APP_NAME} (&ldquo;the
        App&rdquo;), you agree to these Terms of Use. If you do not agree, do
        not use the App.
      </p>

      <h2 id="license">License</h2>
      <p>
        We grant you a personal, non-exclusive, non-transferable, revocable
        license to use the App for your own non-commercial purposes, subject
        to these terms and the rules of the app store you downloaded it
        from.
      </p>

      <h2 id="your-content-and-responsibilities">Your content and responsibilities</h2>
      <p>
        You are responsible for the information you enter into the App,
        including details about other people. You agree to use the App in
        compliance with applicable laws, including privacy laws, and to
        obtain any consent required before recording information about
        others. You choose where exported backups are stored or shared and
        are responsible for those copies. System device backups may also
        contain app data according to your settings. We do not provide a
        directory server or automatic app-managed synchronization.
      </p>

      <h2 id="in-app-purchases">In-app purchases</h2>
      <p>
        The free version allows one building and up to 15 residents.
        Premium Unlock is a single non-consumable purchase that removes those
        limits. There is no subscription or automatic renewal. Purchases and
        refunds are handled by the App Store or Google Play under their terms.
        Purchase and restore need internet; RevenueCat checks Premium access
        at startup and during those flows. Restore Purchases is available on
        the paywall and in Settings.
      </p>

      <h2 id="disclaimer-of-warranties">Disclaimer of warranties</h2>
      <p>
        The App is provided &ldquo;as is&rdquo; and &ldquo;as
        available&rdquo; without warranties of any kind, whether express or
        implied. We do not warrant that the App will be uninterrupted,
        error-free, or that data stored on your device cannot be lost.
      </p>

      <h2 id="limitation-of-liability">Limitation of liability</h2>
      <p>
        To the maximum extent permitted by law, we will not be liable for any
        indirect, incidental, or consequential damages, or for any loss of
        data, arising from your use of the App.
      </p>

      <h2 id="changes">Changes</h2>
      <p>
        We may update these terms from time to time. Continued use of the App
        after changes take effect constitutes acceptance of the revised
        terms.
      </p>

      <h2 id="contact">Contact</h2>
      <p>
        Questions about these terms? Email us at{' '}
        <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a>.
      </p>
    </LegalPage>
  )
}
