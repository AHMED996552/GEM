import React, { FormEvent, useId, useRef, useState } from 'react'

import { ApiClient } from '../../api/client'

type Locale = 'ar' | 'en'

interface Citation {
  citation_id: string
  title: string
  source_url: string
  locale: Locale
}

interface ChatResponse {
  request_id: string
  status?: 'ok' | 'partial' | 'degraded'
  answer?: { text: string; locale: Locale; translation_status: 'original' | 'machine_translated' }
  citations?: Citation[]
  guard?: { decision: 'allow' | 'qualify' | 'clarify' | 'redirect' | 'block'; reason_code: string }
  proposed_actions?: Array<{ type: string }>
  error?: { code: string; message: string; retry_after_seconds?: number }
}

const chatClient = new ApiClient({ baseUrl: '/api/v1' })

const makeRequestId = (): string => crypto.randomUUID()

export const Chat: React.FC = () => {
  const textareaId = useId()
  const [locale, setLocale] = useState<Locale>('en')
  const [message, setMessage] = useState('')
  const [lastMessage, setLastMessage] = useState('')
  const [response, setResponse] = useState<ChatResponse | null>(null)
  const [isSending, setIsSending] = useState(false)
  const [networkError, setNetworkError] = useState<string | null>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const send = async (text: string) => {
    const trimmed = text.trim()
    if (!trimmed || isSending) return

    setIsSending(true)
    setNetworkError(null)
    setResponse(null)
    setLastMessage(trimmed)
    try {
      const result = await chatClient.post<ChatResponse>('/chat', {
        request_id: makeRequestId(),
        locale,
        message: trimmed,
      })
      setResponse(result)
    } catch {
      setNetworkError('The Concierge could not be reached. Please try again.')
    } finally {
      setIsSending(false)
      textareaRef.current?.focus()
    }
  }

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    void send(message)
  }

  const retry = () => void send(lastMessage)
  const error = response?.error
  const answer = response?.answer
  const canRetry = Boolean(lastMessage) && (networkError || error || response?.status === 'degraded' || response?.proposed_actions?.some((action) => action.type === 'retry'))

  return (
    <main className="chat-shell" dir={locale === 'ar' ? 'rtl' : 'ltr'}>
      <section className="chat-card" aria-labelledby="chat-title">
        <header className="chat-header">
          <div>
            <p className="eyebrow">Grand Egyptian Museum</p>
            <h1 id="chat-title">Ask the Concierge</h1>
            <p>Ask about GEM history, artefacts, places, or what is nearby.</p>
          </div>
          <label className="locale-control">
            <span>Language</span>
            <select value={locale} onChange={(event) => setLocale(event.target.value as Locale)} aria-label="Chat language">
              <option value="en">English</option>
              <option value="ar">العربية</option>
            </select>
          </label>
        </header>

        <form onSubmit={submit} className="chat-form">
          <label htmlFor={textareaId}>Your question</label>
          <textarea
            ref={textareaRef}
            id={textareaId}
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            maxLength={1000}
            placeholder={locale === 'ar' ? 'اكتب سؤالك عن المتحف المصري الكبير' : 'Ask a question about GEM'}
            disabled={isSending}
            required
            rows={4}
          />
          <div className="form-row">
            <span aria-live="polite">{message.length}/1000</span>
            <button type="submit" disabled={isSending || !message.trim()}>
              {isSending ? 'Sending…' : 'Send question'}
            </button>
          </div>
        </form>

        <section className="chat-result" aria-live="polite" aria-atomic="true" aria-label="Concierge response">
          {isSending && <p>Finding approved information…</p>}
          {networkError && <p className="error-message" role="alert">{networkError}</p>}
          {error && <p className="error-message" role="alert">{error.message}</p>}
          {answer && (
            <>
              <div className={`guard-status guard-${response?.guard?.decision ?? 'unknown'}`}>
                {response?.guard?.decision ?? 'response'}
              </div>
              {answer.translation_status === 'machine_translated' && (
                <p className="translation-label">machine translation, not reviewed</p>
              )}
              <p className="answer-text">{answer.text}</p>
              {response?.status === 'degraded' && <p className="limitation">Static approved content is shown while the Concierge is limited.</p>}
              {response?.citations && response.citations.length > 0 && (
                <section aria-labelledby="citations-title">
                  <h2 id="citations-title">Sources</h2>
                  <ol className="citation-list">
                    {response.citations.map((citation) => (
                      <li key={citation.citation_id}>
                        <a href={citation.source_url} target="_blank" rel="noreferrer">
                          {citation.title} <span lang={citation.locale}>({citation.locale})</span>
                        </a>
                      </li>
                    ))}
                  </ol>
                </section>
              )}
            </>
          )}
          {canRetry && (
            <button type="button" className="retry-button" onClick={retry} disabled={isSending}>
              Retry
            </button>
          )}
        </section>
      </section>
    </main>
  )
}
