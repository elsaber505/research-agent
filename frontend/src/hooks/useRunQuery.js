import { useCallback } from 'react'
import { streamRun } from '../streamRun'

export function useRunQuery(onUpdate) {
  return useCallback(async (sessionId, query) => {
    try {
      await streamRun(query, {
        onEvent(event) {
          if (event.type === 'log') {
            onUpdate(sessionId, { appendLog: event.message })
          } else if (event.type === 'report') {
            onUpdate(sessionId, { report: event.content })
          } else if (event.type === 'error') {
            onUpdate(sessionId, { status: 'error', error: event.message })
          } else if (event.type === 'done') {
            onUpdate(sessionId, { status: 'done' })
          }
        },
        onReconnecting: () => onUpdate(sessionId, { reconnecting: true }),
        onConnected: () => onUpdate(sessionId, { reconnecting: false }),
      })
    } catch (err) {
      onUpdate(sessionId, { status: 'error', error: err.message })
    }
  }, [onUpdate])
}
