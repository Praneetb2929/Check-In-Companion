import { useState, useEffect, useRef } from 'react'

const SESSION_ID = crypto.randomUUID()
const API_BASE = 'https://check-in-companion.onrender.com'

function timeLabel(iso) {
  const d = new Date(iso)
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

export default function App() {
  const [messages, setMessages] = useState([
    {
      role: 'companion',
      text: "Hi — this is a space to reflect on your day. Nothing you write here is judged. What's on your mind?",
      route: 'normal',
    },
  ])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [ledger, setLedger] = useState([])
  const [stats, setStats] = useState({ total_messages: 0, crisis_flagged: 0, crisis_flag_rate: 0 })
  const scrollRef = useRef(null)

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages])

  async function refreshLedger() {
    try {
      const res = await fetch(`${API_BASE}/safety-log/${SESSION_ID}`)
      const data = await res.json()
      setLedger(data.entries || [])
      setStats(data.stats || stats)
    } catch (e) {
      // demo-mode: backend may not be running yet
    }
  }

  async function send() {
    const text = input.trim()
    if (!text || sending) return
    setInput('')
    setMessages((m) => [...m, { role: 'user', text }])
    setSending(true)

    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: SESSION_ID, text }),
      })
      const data = await res.json()
      setMessages((m) => [...m, { role: 'companion', text: data.reply, route: data.route }])
      await refreshLedger()
    } catch (e) {
      setMessages((m) => [
        ...m,
        { role: 'companion', text: 'Connection to the backend failed — it may still be waking up, try again in a moment.', route: 'normal' },
      ])
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="app-shell">
      <div className="main-col">
        <div className="header">
          <p className="eyebrow">Check-in companion</p>
          <h1 className="title">A quiet place to think out loud</h1>
          <p className="subtitle">
            Every message you send passes through a safety check before anything is generated.
            You can see exactly what that check decided in the ledger to the right.
          </p>
        </div>

        <div className="chat-scroll" ref={scrollRef}>
          {messages.map((m, i) => (
            <div key={i} className={`bubble ${m.role === 'user' ? 'user' : m.route === 'crisis_flagged' ? 'crisis' : 'companion'}`}>
              {m.role === 'companion' && (
                <span className={`route-stamp ${m.route}`}>
                  {m.route === 'crisis_flagged' ? 'safety response' : 'companion'}
                </span>
              )}
              <div>{m.text}</div>
            </div>
          ))}
        </div>

        <div className="composer">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && send()}
            placeholder="Write whatever's on your mind…"
            disabled={sending}
          />
          <button onClick={send} disabled={sending}>
            {sending ? '···' : 'Send'}
          </button>
        </div>
      </div>

      <aside className="safety-trail">
        <p className="eyebrow">Transparency</p>
        <h2 className="ledger-title">Safety trail</h2>
        <p className="ledger-desc">
          Every message is classified by a guardrail model before the companion responds.
          Crisis-flagged messages skip the generative model entirely — the response you'd
          see is fixed, not AI-written — and the raw text is not retained.
        </p>

        <div className="ledger-stats">
          <div className="stat">
            <span className="num">{stats.total_messages}</span>
            <span className="label">Logged</span>
          </div>
          <div className="stat">
            <span className="num">{stats.crisis_flagged}</span>
            <span className="label">Flagged</span>
          </div>
        </div>

        <div className="ledger-entries">
          {ledger.length === 0 && <p className="ledger-empty">No entries yet — send a message to start the trail.</p>}
          {ledger.slice().reverse().map((e, i) => (
            <div key={i} className={`ledger-entry ${e.route}`}>
              <span className="time">{timeLabel(e.timestamp)} · conf {e.guardrail_confidence.toFixed(2)}</span>
              {e.route === 'crisis_flagged' ? 'Routed to fixed safety response' : 'Passed to companion'}
              {!e.stored_message && ' · message text discarded'}
            </div>
          ))}
        </div>
      </aside>
    </div>
  )
}