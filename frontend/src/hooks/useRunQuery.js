import { useCallback } from 'react'

export function useRunQuery(onUpdate) {
  return useCallback(async (sessionId, query) => {
    try {
      const res = await fetch('/api/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query }),
      })

      if (!res.ok) {
        onUpdate(sessionId, { status: 'error', error: `Server error: ${res.status}` })
        return
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop()

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const event = JSON.parse(line.slice(6))

          if (event.type === 'log') {
            onUpdate(sessionId, { appendLog: event.message })
          } else if (event.type === 'report') {
            onUpdate(sessionId, { report: event.content })
          } else if (event.type === 'error') {
            onUpdate(sessionId, { status: 'error', error: event.message })
          } else if (event.type === 'done') {
            onUpdate(sessionId, { status: 'done' })
          }
        }
      }
    } catch (err) {
      onUpdate(sessionId, { status: 'error', error: err.message })
    }
  }, [onUpdate])
}
