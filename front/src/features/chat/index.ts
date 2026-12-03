import React, { FormEvent, useId, useRef, useState } from 'react'

import { ApiClient } from '../../api/client'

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
  guard?: { decision: 'allow' | 'qualify' | 'clarify' | 'redirect' | 'block'; reason_code: string }
  proposed_actions?: Array<{ type: string }>
  error?: { code: string; message: string; retry_after_seconds?: number }
}

interface TranscriptionResponse { request_id: string; transcript: string; locale: 'ar' | 'en' | 'auto' }

interface ConversationContextMessage {
  role: 'visitor' | 'concierge' | 'specialist'
  content: string
  specialist?: string
}

const chatClient = new ApiClient({ baseUrl: '/api/v1' })

const makeRequestId = (): string => crypto.randomUUID()

const toPcmWav = async (recording: Blob): Promise<Blob> => {
  const context = new AudioContext()
  try {
    const decoded = await context.decodeAudioData(await recording.arrayBuffer())
    const targetRate = 16_000
    const outputLength = Math.ceil(decoded.length * targetRate / decoded.sampleRate)
    const channels = Array.from({ length: decoded.numberOfChannels }, (_, index) => decoded.getChannelData(index))
    const wav = new ArrayBuffer(44 + outputLength * 2)
    const view = new DataView(wav)
    const writeText = (offset: number, value: string) => {
      for (let index = 0; index < value.length; index += 1) view.setUint8(offset + index, value.charCodeAt(index))
    }
    writeText(0, 'RIFF'); view.setUint32(4, 36 + outputLength * 2, true); writeText(8, 'WAVE')
    writeText(12, 'fmt '); view.setUint32(16, 16, true); view.setUint16(20, 1, true)
    view.setUint16(22, 1, true); view.setUint32(24, targetRate, true); view.setUint32(28, targetRate * 2, true)
    view.setUint16(32, 2, true); view.setUint16(34, 16, true); writeText(36, 'data')
    view.setUint32(40, outputLength * 2, true)
    const sampleStep = decoded.sampleRate / targetRate
    for (let index = 0; index < outputLength; index += 1) {
      const position = index * sampleStep
      const first = Math.min(Math.floor(position), decoded.length - 1)
      const second = Math.min(first + 1, decoded.length - 1)
      const fraction = position - first
      let sample = 0
      for (const channel of channels) sample += channel[first] + (channel[second] - channel[first]) * fraction
      sample = Math.max(-1, Math.min(1, sample / channels.length))
      view.setInt16(44 + index * 2, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true)
    }
    return new Blob([wav], { type: 'audio/wav' })
  } finally { await context.close() }
}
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
  const [isRecording, setIsRecording] = useState(false)
  const [isTranscribing, setIsTranscribing] = useState(false)
  const [isSpeaking, setIsSpeaking] = useState(false)
  const [voiceError, setVoiceError] = useState<string | null>(null)
  const [transcriptReview, setTranscriptReview] = useState(false)
  const [messageInput, setMessageInput] = useState<'text' | 'voice_transcript'>('text')
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const lastRequestContextRef = useRef<ConversationContextMessage[]>([])
  const recorderRef = useRef<MediaRecorder | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const chunksRef = useRef<BlobPart[]>([])
  const playerRef = useRef<HTMLAudioElement | null>(null)
  const audioUrlRef = useRef<string | null>(null)
  const lastMessageInputRef = useRef<'text' | 'voice_transcript'>('text')

  const voiceCopy = locale === 'ar'
    ? { record: 'اسأل بالصوت', stop: 'إيقاف التسجيل', transcribing: 'جارٍ تحويل الصوت…', playback: 'استمع إلى الإجابة', privacy: 'يُعالج الصوت محليًا على خادم التطبيق ثم يُحذف. الصوت العربي فصيح عام وقد تختلف لهجته عن المصرية.', failed: 'تعذّر استخدام الصوت. يمكنك كتابة سؤالك.' }
    : { record: 'Ask by voice', stop: 'Stop recording', transcribing: 'Transcribing…', playback: 'Play answer', privacy: 'Audio is processed on this app server and discarded after transcription. Arabic playback uses a general Arabic voice.', failed: 'Voice is unavailable. You can type your question.' }

  useEffect(() => () => {
    recorderRef.current?.stop()
    streamRef.current?.getTracks().forEach((track) => track.stop())
    playerRef.current?.pause()
    if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current)
  }, [])

  const send = async (text: string, contextOverride?: ConversationContextMessage[], inputKind: 'text' | 'voice_transcript' = messageInput) => {
    const trimmed = text.trim()
    if (!trimmed || isSending) return

    const requestContext = contextOverride ?? conversationContext
    lastRequestContextRef.current = requestContext
    lastMessageInputRef.current = inputKind
    setMessageInput('text')
    setTranscriptReview(false)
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
        input: inputKind,
        ...(character ? { character_id: character } : {}),
      }, { 'X-Session-ID': sessionId })
      setResponse(result)
      const assistantText = result.answer?.text
      if (assistantText) {
        setConversationContext([
          ...requestContext,
          { role: 'visitor', content: trimmed },
          { role: 'concierge', content: assistantText },
        ].slice(-20))
      }
    } catch {
      setNetworkError('The Concierge could not be reached. Please try again.')
    } finally {
      setIsSending(false)
      textareaRef.current?.focus()
    }
  }

  const transcribe = async (blob: Blob) => {
    setIsTranscribing(true)
    setVoiceError(null)
    try {
      const form = new FormData()
      form.append('audio', await toPcmWav(blob), 'question.wav')
      form.append('locale', locale)
      const result = await fetch('/api/v1/voice/transcribe', { method: 'POST', body: form })
      if (!result.ok) throw new Error(voiceCopy.failed)
      const payload = await result.json() as TranscriptionResponse
      if (!payload.transcript?.trim()) throw new Error(voiceCopy.failed)
      setMessage(payload.transcript)
      setMessageInput('voice_transcript')
      setTranscriptReview(true)
      textareaRef.current?.focus()
    } catch { setVoiceError(voiceCopy.failed) }
    finally { setIsTranscribing(false); chunksRef.current = [] }
  }

  const toggleRecording = async () => {
    if (isRecording) { recorderRef.current?.stop(); setIsRecording(false); return }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') { setVoiceError(voiceCopy.failed); return }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      const recorder = new MediaRecorder(stream)
      recorderRef.current = recorder
      chunksRef.current = []
      recorder.ondataavailable = (event) => { if (event.data.size) chunksRef.current.push(event.data) }
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop())
        streamRef.current = null
        void transcribe(new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' }))
      }
      recorder.start()
      setIsRecording(true)
      setVoiceError(null)
    } catch { setVoiceError(voiceCopy.failed); streamRef.current?.getTracks().forEach((track) => track.stop()) }
  }

  const playAnswer = async () => {
    if (!answer?.text || isSpeaking) return
    setIsSpeaking(true)
    try {
      const result = await fetch('/api/v1/voice/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ request_id: makeRequestId(), text: answer.text, locale: answer.locale }) })
      if (!result.ok) throw new Error()
      const url = URL.createObjectURL(await result.blob())
      audioUrlRef.current = url
      const player = new Audio(url)
      playerRef.current = player
      await new Promise<void>((resolve, reject) => { player.onended = resolve; player.onerror = reject; void player.play().catch(reject) })
    } catch { setVoiceError(voiceCopy.failed) }
    finally { playerRef.current = null; if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current); audioUrlRef.current = null; setIsSpeaking(false) }
  }

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    void send(message)
  }

  const retry = () => void send(lastMessage, lastRequestContextRef.current, lastMessageInputRef.current)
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
          <button type="button" className={`voice-record-button${isRecording ? ' is-recording' : ''}`} onClick={() => void toggleRecording()} disabled={isSending || isTranscribing} aria-pressed={isRecording}>
            {isRecording ? voiceCopy.stop : voiceCopy.record}
          </button>
          <textarea
            ref={textareaRef}
            id={textareaId}
            value={message}
            onChange={(event) => { setMessage(event.target.value); setVoiceError(null) }}
            maxLength={1000}
            placeholder={locale === 'ar' ? 'اكتب سؤالك عن المتحف المصري الكبير' : 'Ask a question about GEM'}
            disabled={isSending || isRecording || isTranscribing}
            required
            rows={4}
          />
          <div className="form-row">
            <span aria-live="polite">{message.length}/1000</span>
            <button type="submit" disabled={isSending || isRecording || isTranscribing || !message.trim()}>
              {isTranscribing ? voiceCopy.transcribing : isSending ? 'Sending…' : 'Send question'}
            </button>
          </div>
          <p className="voice-privacy-note">{voiceCopy.privacy}</p>
          {transcriptReview && <p className="voice-status" role="status">راجع النص وعدّله قبل الإرسال.</p>}
          {voiceError && <p className="error-message voice-error" role="alert">{voiceError}</p>}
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
              <button type="button" className="play-answer-button" onClick={() => void playAnswer()} disabled={isSpeaking}>
                {isSpeaking ? (locale === 'ar' ? 'جارٍ التشغيل…' : 'Playing…') : voiceCopy.playback}
              </button>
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
