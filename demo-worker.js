// Load the Python analysis tools on demand for free-form demo questions.
const runtime = 'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/'
let ready
async function initialize() {
  importScripts(runtime + 'pyodide.js')
  const py = await loadPyodide({ indexURL: runtime })
  await py.loadPackage('pandas')
  const response = await fetch('./analysis.zip')
  if (!response.ok) throw new Error('Sample data unavailable')
  py.unpackArchive(await response.arrayBuffer(), 'zip')
  py.runPython('from agents.demo_analysis import run_demo_analysis')
  return py
}
self.onmessage = async ({ data }) => {
  try {
    const py = await (ready ||= initialize())
    py.globals.set('question', data)
    self.postMessage({ answer: py.runPython('run_demo_analysis(question)') })
  } catch {
    ready = undefined
    self.postMessage({ error: true })
  }
}
