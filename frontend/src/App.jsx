import { useCallback, useRef, useState } from 'react'
import { SessionCard } from './components/SessionCard'
import { useRunQuery } from './hooks/useRunQuery'
import './app.css'

let nextId = 0

function makeSession(query) {
  return { id: nextId++, query, log: [], report: null, error: null, status: 'running' }
}

export default function App() {
  const [sessions, setSessions] = useState([])
  const [input, setInput] = useState('')
  const bottomRef = useRef(null)

  const updateSession = useCallback((id, patch) => {
    setSessions(prev => prev.map(s => {
      if (s.id !== id) return s
      if (patch.appendLog) return { ...s, log: [...s.log, patch.appendLog] }
      return { ...s, ...patch }
    }))
  }, [])

  const runQuery = useRunQuery(updateSession)

  function handleSubmit(e) {
    e.preventDefault()
    const query = input.trim()
    if (!query) return

    const session = makeSession(query)
    setSessions(prev => [...prev, session])
    setInput('')
    runQuery(session.id, query)

    // Scroll to the new session after render
    setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: 'smooth' }), 50)
  }

  return (
    <div className="layout">
      <header>
        <h1>Research <span>Agent</span></h1>
        <p className="subtitle">Enter a topic to get a synthesized research report.</p>
      </header>

      <main>
        {sessions.length === 0 && (
          <p className="empty">No queries yet. Submit one below to get started.</p>
        )}
        {sessions.map(s => (
          <SessionCard key={s.id} session={s} />
        ))}
        <div ref={bottomRef} />
      </main>

      <footer>
        <form className="query-form" onSubmit={handleSubmit}>
          <input
            type="text"
            value={input}
            onChange={e => setInput(e.target.value)}
            placeholder="e.g. attention mechanisms in transformer models"
            autoComplete="off"
            aria-describedby="privacy-notice"
          />
          <button type="submit" disabled={!input.trim()}>Run</button>
        </form>
        <p className="privacy-notice" id="privacy-notice">
          Please don’t enter sensitive or personal information. Queries are processed
          by Google Gemini, and Google may use them to improve its products, including
          through human review.
        </p>
      </footer>
    </div>
  )
}
