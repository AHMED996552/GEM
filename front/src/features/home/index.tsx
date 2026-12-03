import { useEffect, useState } from 'react'

import { ApiClient } from '../../api/client'
import type { Locale } from '../../i18n'

const homeClient = new ApiClient({ baseUrl: '/api/v1' })

interface HomeContent {
  story: { title: string; text: string }
  featured_section: { locale: Locale; title: string; text: string; locale_status: 'available' | 'unavailable' }
  main_image: { url: string; alt: string }
  primary_action: { label: string; target: string }
  visit_info_url: string
}

interface HomeResponse {
  locale: Locale
  locale_status: 'available' | 'fallback'
  home: HomeContent
}

const labels = {
  en: {
    language: 'Language',
    visit: 'Plan your official visit',
    loading: 'Loading the museum story…',
    error: 'The home page could not be loaded. Please try again.',
    unavailable: 'The Arabic version of this section is not available. It is shown in English.',
  },
  ar: {
    language: 'اللغة',
    visit: 'خطط لزيارتك الرسمية',
    loading: 'جارٍ تحميل حكاية المتحف…',
    error: 'تعذر تحميل الصفحة الرئيسية. يرجى المحاولة مرة أخرى.',
    unavailable: 'النسخة العربية من هذا القسم غير متاحة. يُعرض القسم باللغة الإنجليزية.',
  },
} as const

export function Home(): JSX.Element {
  const [locale, setLocale] = useState<Locale>('en')
  const [content, setContent] = useState<HomeContent | null>(null)
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')

  useEffect(() => {
    const controller = new AbortController()
    setStatus('loading')

    homeClient.get<HomeResponse>(`/home?locale=${locale}`)
      .then((response) => {
        if (!controller.signal.aborted) {
          setContent(response.home)
          setStatus('ready')
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setStatus('error')
      })

    return () => controller.abort()
  }, [locale])

  const copy = labels[locale]
  const direction = locale === 'ar' ? 'rtl' : 'ltr'

  return (
    <main className="home-shell" dir={direction} lang={locale}>
      <nav className="home-nav" aria-label={locale === 'ar' ? 'التنقل الرئيسي' : 'Primary navigation'}>
        <span className="home-wordmark">GEM</span>
        <label className="locale-control" htmlFor="home-locale">
          {copy.language}
          <select id="home-locale" value={locale} onChange={(event) => setLocale(event.target.value as Locale)}>
            <option value="en">English</option>
            <option value="ar">العربية</option>
          </select>
        </label>
      </nav>

      {status === 'loading' && <p className="home-status" role="status">{copy.loading}</p>}
      {status === 'error' && <p className="home-status error-message" role="alert">{copy.error}</p>}

      {status === 'ready' && content && (
        <section className="home-hero" aria-labelledby="home-title">
          <img className="home-image" src={content.main_image.url} alt={content.main_image.alt} />
          <div className="home-copy">
            <p className="eyebrow">{locale === 'ar' ? 'اكتشف مصر القديمة' : 'Discover ancient Egypt'}</p>
            <h1 id="home-title">{content.story.title}</h1>
            <p>{content.story.text}</p>
            <a className="home-primary-action" href={content.primary_action.target}>
              {content.primary_action.label}
            </a>
            <a className="home-visit-link" href={content.visit_info_url} target="_blank" rel="noreferrer">
              {copy.visit}
              <span className="sr-only"> {locale === 'ar' ? '(يفتح في علامة تبويب جديدة)' : '(opens in a new tab)'}</span>
            </a>
          </div>
        </section>
      )}

      {status === 'ready' && content && (
        <section className="home-featured-section" lang={content.featured_section.locale} dir="ltr" aria-labelledby="featured-title">
          {content.featured_section.locale_status === 'unavailable' && (
            <p className="locale-unavailable" role="note">{copy.unavailable}</p>
          )}
          <h2 id="featured-title">{content.featured_section.title}</h2>
          <p>{content.featured_section.text}</p>
        </section>
      )}
    </main>
  )
}
