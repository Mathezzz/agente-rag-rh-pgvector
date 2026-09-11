import { useState } from 'react'
import ChatPage from './pages/ChatPage'
import IngestPage from './pages/IngestPage'

type Tab = 'chat' | 'ingest'

function App() {
  const [tab, setTab] = useState<Tab>('chat')

  return (
    <div className="app">
      <header className="app__header">
        <h1>Agente RAG de RH</h1>
        <nav className="app__nav">
          <button className={tab === 'chat' ? 'active' : ''} onClick={() => setTab('chat')}>
            Chat
          </button>
          <button className={tab === 'ingest' ? 'active' : ''} onClick={() => setTab('ingest')}>
            Ingestão / Gestão
          </button>
        </nav>
      </header>
      <main className="app__content">{tab === 'chat' ? <ChatPage /> : <IngestPage />}</main>
    </div>
  )
}

export default App