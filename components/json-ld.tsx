// Structured data (schema.org JSON-LD) rendered into the static HTML, so crawlers
// see it without running JavaScript. It must describe only what the page shows.
export function JsonLd({ data }: { data: Record<string, unknown> }) {
  return (
    <script
      type="application/ld+json"
      // `<` is escaped so text inside the data can never close the script tag.
      dangerouslySetInnerHTML={{ __html: JSON.stringify(data).replace(/</g, '\\u003c') }}
    />
  )
}
