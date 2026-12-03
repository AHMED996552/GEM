import React, { FormEvent, useId, useRef, useState } from 'react'

import { ApiClient } from '../../api/client'
import { GuardState } from '../../components'
import { PlaceAnswer, type PlaceBlock } from '../places'

type Locale = 'ar' | 'en'

interface Citation {
  citation_id: string
  title: string
  source_url: string
  locale: Locale
}

interface CharacterMetadata {
  id: 'khufu' | 'ahmose-i' | 'cleopatra-vii'
  label: 'role-play'
  era: string
}

type CharacterId = CharacterMetadata['id']

interface TourEvidence {
  content_id: string
  chunk_id: string
  locale: Locale
}

interface TourStop {
  order: number
  place_id: string
  name: string
  reason: string | null
  location_note?: string
  evidence?: TourEvidence[]
}

interface Tour {
  tour_id: string
  name: string
  stops: TourStop[]
}

interface ChatResponse {
  request_id: string
  status?: 'ok' | 'partial' | 'degraded'
  answer?: { text: string; locale: Locale; translation_status: 'original' | 'machine_translated' }
  citations?: Citation[]
  character?: CharacterMetadata
  tour?: Tour | null
  place?: PlaceBlock | null
  guard?: { decision: 'allow' | 'qualify' | 'clarify' | 'redirect' | 'block'; reason_code: string }
  proposed_actions?: Array<{ type: string }>
  error?: { code: string; message: string; retry_after_seconds?: number }
}

interface ConversationContextMessage {
  role: 'visitor' | 'concierge' | 'specialist'
  content: string
  specialist?: string
}

const chatClient = new ApiClient({ baseUrl: '/api/v1' })

const makeRequestId = (): string => crypto.randomUUID()
const sessionStorageKey = 'gem-chat-session-id'

const getSessionId = (): string => {
  try {
    const existing = window.localStorage.getItem(sessionStorageKey)
    if (existing) return existing
    const sessionId = crypto.randomUUID()
    window.localStorage.setItem(sessionStorageKey, sessionId)
    return sessionId
  } catch {
    return crypto.randomUUID()
  }
}

export const Chat: React.FC = () => {
  const textareaId = useId()
  const characterId = useId()
  const [locale, setLocale] = useState<Locale>('en')
  const [character, setCharacter] = useState<CharacterId | ''>('')
  const [sessionId] = useState(getSessionId)
  const [message, setMessage] = useState('')
  const [lastMessage, setLastMessage] = useState('')
  const [response, setResponse] = useState<ChatResponse | null>(null)
  const [conversationContext, setConversationContext] = useState<ConversationContextMessage[]>([])
  const [isSending, setIsSending] = useState(false)
  const [networkError, setNetworkError] = useState<string | null>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const lastRequestContextRef = useRef<ConversationContextMessage[]>([])

  const send = async (text: string, contextOverride?: ConversationContextMessage[]) => {
    const trimmed = text.trim()
    if (!trimmed || isSending) return

    const requestContext = contextOverride ?? conversationContext
    lastRequestContextRef.current = requestContext
    setIsSending(true)
    setNetworkError(null)
    setResponse(null)
    setLastMessage(trimmed)
    try {
      const result = await chatClient.post<ChatResponse>('/chat', {
        request_id: makeRequestId(),
        conversation_id: sessionId,
        conversation_context: requestContext.slice(-20),
        locale,
        message: trimmed,
        ...(character ? { character_id: character } : {}),
      }, { 'X-Session-ID': sessionId })
      setResponse(result)
      const assistantText = result.answer?.text
      if (assistantText) {
        const nextContext: ConversationContextMessage[] = [
          ...requestContext,
          { role: 'visitor', content: trimmed },
          { role: 'concierge', content: assistantText },
        ]
        setConversationContext(nextContext.slice(-20))
      }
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

  const retry = () => void send(lastMessage, lastRequestContextRef.current)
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
          <label className="character-control" htmlFor={characterId}>
            <span>Character Guide (optional)</span>
            <select
              id={characterId}
              value={character}
              onChange={(event) => setCharacter(event.target.value as CharacterId | '')}
              disabled={isSending}
            >
              <option value="">No character</option>
              <option value="khufu">Khufu</option>
              <option value="ahmose-i">Ahmose I</option>
              <option value="cleopatra-vii">Cleopatra VII</option>
            </select>
          </label>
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
              <GuardState decision={response?.guard?.decision} locale={locale} />
              {response?.character && (
                <p className="character-context">
                  <span className="character-label">{response.character.label}</span>
                  <span>{response.character.era}</span>
                </p>
              )}
              {answer.translation_status === 'machine_translated' && (
                <p className="translation-label">machine translation, not reviewed</p>
              )}
              <p className="answer-text">{answer.text}</p>
              <PlaceAnswer block={response?.place} locale={locale} onChoose={(question) => void send(question)} />
              {response?.tour && (
                <section className="tour-itinerary" aria-labelledby="tour-title">
                  <h2 id="tour-title">{response.tour.name}</h2>
                  <ol className="tour-stop-list">
                    {response.tour.stops.map((stop) => (
                      <li key={stop.place_id} value={stop.order}>
                        <h3>{stop.name}</h3>
                        {stop.reason
                          ? <p>{stop.reason}</p>
                          : <p className="tour-stop-unavailable">No approved description is available for this stop.</p>}
                        {stop.location_note && <p className="tour-stop-unavailable">{stop.location_note}</p>}
                        {stop.evidence && stop.evidence.length > 0 && (
                          <ul className="tour-stop-evidence" aria-label={`Approved evidence for ${stop.name}`}>
                            {stop.evidence.map((evidence) => (
                              <li key={evidence.chunk_id}>
                                Approved content {evidence.content_id}, excerpt {evidence.chunk_id}
                                {' '}<span lang={evidence.locale}>({evidence.locale})</span>
                              </li>
                            ))}
                          </ul>
                        )}
                      </li>
                    ))}
                  </ol>
                </section>
              )}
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
