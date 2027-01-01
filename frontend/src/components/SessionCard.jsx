import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'

// Reports quote text from papers, so treat them as untrusted. react-markdown
// escapes raw HTML and strips unsafe link URLs; images are dropped because they
// would make the visitor's browser contact arbitrary servers.
const DISALLOWED = ['img']
const COMPONENTS = {
  a: ({ href, children }) => <a href={href} target="_blank" rel="noreferrer">{children}</a>,
}

export function SessionCard({ session }) {
  const logRef = useRef(null)
  const [collapsed, setCollapsed] = useState(false)
  const isRunning = session.status === 'running'

  useEffect(() => {
    if (logRef.current) {
      logRef.current.scrollTop = logRef.current.scrollHeight
    }
  }, [session.log])

  // Auto-collapse when a newer session starts running (caller sets collapsed)
  const statusLabel = isRunning ? (session.reconnecting ? 'Reconnecting…' : 'Running…') : session.status === 'error' ? 'Error' : 'Done'
  const statusClass = isRunning ? 'status running' : session.status === 'error' ? 'status error' : 'status done'

  return (
    <div className="session-card">
      <div className="session-header" onClick={() => setCollapsed(c => !c)}>
        <span className="session-query">{session.query}</span>
        <div className="session-meta">
          <span className={statusClass}>{statusLabel}</span>
          <span className="collapse-toggle">{collapsed ? '▸' : '▾'}</span>
        </div>
      </div>

      {!collapsed && (
        <div className="session-body">
          {session.log.length > 0 && (
            <div className="log-section">
              <div className="section-label">
                {isRunning && <span className="dot" />}
                Progress
              </div>
              <div className="log" ref={logRef}>
                {session.log.map((line, i) => <div key={i}>{line}</div>)}
              </div>
            </div>
          )}

          {session.error && (
            <div className="error-msg">{session.error}</div>
          )}

          {session.report && (
            <div className="report-section">
              <div className="section-label">Report</div>
              <div className="report-body">
                <Markdown disallowedElements={DISALLOWED} components={COMPONENTS}>
                  {session.report}
                </Markdown>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
