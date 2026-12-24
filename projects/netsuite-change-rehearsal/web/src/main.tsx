import '@fontsource/ibm-plex-mono/latin-400.css'
import '@fontsource/ibm-plex-sans/latin-400.css'
import '@fontsource/ibm-plex-sans/latin-600.css'
import { Component, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import { forget } from './state'
import './style.css'

class LastResort extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError = () => ({ failed: true })
  render() {
    if (!this.state.failed) return this.props.children
    return (
      <main>
        <h1>This page ran into an error</h1>
        <p>Your edits could not be shown. Starting over loads the sample data again.</p>
        <button type="button" onClick={() => { forget(); location.hash = ''; location.reload() }}>Start over</button>
      </main>
    )
  }
}

createRoot(document.getElementById('root')!).render(<LastResort><App /></LastResort>)
