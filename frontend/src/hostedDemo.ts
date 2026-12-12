let worker: Worker | undefined
export async function hostedAnswer(question: string, signal: AbortSignal, period: string) {
  return new Promise<string>((resolve, reject) => {
    signal.throwIfAborted()
    const current = worker ??= new Worker('./demo-worker.js')
    function stop() {
      current.terminate()
      worker = undefined
      cleanup()
      reject(new Error('Analysis unavailable'))
    }
    function cleanup() {
      signal.removeEventListener('abort', stop)
      current.onmessage = current.onerror = null
    }
    current.onerror = stop
    current.onmessage = ({data}) => {
      if (typeof data.answer !== 'string') return stop()
      cleanup()
      resolve(data.answer)
    }
    signal.addEventListener('abort', stop, { once: true })
    current.postMessage({ question, period })
  })
}
