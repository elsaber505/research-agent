import { useEffect, useRef, useState } from 'react'

function parseMarkdown(md) {
  return md
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/^## (.+)$/gm, '<h2>$1</h2>')
    .replace(/^# (.+)$/gm, '<h1>$1</h1>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noreferrer">$1</a>')
    .replace(/^- (.+)$/gm, '<li>$1</li>')
    .replace(/(<li>.*<\/li>\n?)+/g, s => `<ul>${s}</ul>`)
    .replace(/\n\n/g, '</p><p>')
    .replace(/^(?!<[hula])/gm, '')
    .trim()
    .replace(/^(.+)$/, s => s.startsWith('<') ? s : `<p>${s}</p>`)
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
              <div
                className="report-body"
                dangerouslySetInnerHTML={{ __html: parseMarkdown(session.report) }}
              />
            </div>
          )}
        </div>
      )}
    </div>
  )
}
