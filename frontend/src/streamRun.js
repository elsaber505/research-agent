// The server sends a keepalive every 15s, so this much silence means the
// connection is dead even if the browser hasn't noticed (e.g. after sleep).
const SILENCE_LIMIT_MS = 40_000
const MAX_RETRY_DELAY_MS = 10_000
// Roughly five minutes of failed attempts in a row
const MAX_FAILURES = 32

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))

/**
 * Start a run and pass each of its events to onEvent, reconnecting from the
 * last event received whenever the connection drops. Resolves when the run ends.
 */
export async function streamRun(query, { onEvent, onReconnecting, onConnected }) {
  const created = await fetch('/api/runs', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query }),
  })
  if (!created.ok) throw new Error(`Server error: ${created.status}`)
  const { run_id: runId } = await created.json()

  let received = 0
  let failures = 0

  while (true) {
    const controller = new AbortController()
    let watchdog
    const resetWatchdog = () => {
      clearTimeout(watchdog)
      watchdog = setTimeout(() => controller.abort(), SILENCE_LIMIT_MS)
    }

    let expired = false
    try {
      resetWatchdog()
      const res = await fetch(`/api/runs/${runId}/stream?after=${received}`, {
        signal: controller.signal,
      })
      expired = res.status === 404
      if (!res.ok) throw new Error(`Server error: ${res.status}`)
      onConnected()

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        failures = 0
        resetWatchdog()

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop()

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const event = JSON.parse(line.slice(6))
          received++
          onEvent(event)
          if (event.type === 'done' || event.type === 'error') return
        }
      }
    } catch {
      // Dropped connection: fall through and reconnect
    } finally {
      clearTimeout(watchdog)
    }

    if (expired) {
      throw new Error('This run is no longer available. The server may have restarted. Please run it again.')
    }
    if (++failures > MAX_FAILURES) {
      throw new Error('Lost connection to the server. Please check your connection and try again.')
    }
    onReconnecting()
    await sleep(Math.min(1000 * 2 ** (failures - 1), MAX_RETRY_DELAY_MS))
  }
}
