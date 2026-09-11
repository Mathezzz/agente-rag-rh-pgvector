import { useEffect, useRef, useState } from 'react'
import type { Source } from './types'

interface ChatMessageProps {
  role: 'user' | 'assistant'
  content: string
  sources?: Source[]
}

function ChatMessage({ role, content, sources }: ChatMessageProps) {
  const isUser = role === 'user'
  return (
    <div className={`message ${isUser ? 'message--user' : 'message--assistant'}`}>
      <div className="message__bubble">
        <div className="message__role">{isUser ? 'Você' : 'Assistente de RH'}</div>
        <div className="message__content">{content}</div>
      </div>
      {!isUser && sources && sources.length > 0 && (
        <div className="message__sources">
          <SourcesDropdown sources={sources} />
        </div>
      )}
    </div>
  )
}

function SourcesDropdown({ sources }: { sources: Source[] }) {
  return (
    <details className="sources">
      <summary className="sources__summary">
        Fontes recuperadas pelo retriever ({sources.length})
        <span className="sources__chevron">⌄</span>
      </summary>
      <ul className="sources__list">
        {sources.map((source, index) => (
          <li key={`${source.filename}-${source.chunk_index}-${index}`} className="source">
            <div className="source__header">
              <span className="source__filename">📄 {source.filename || 'arquivo desconhecido'}</span>
              {source.page != null && <span className="source__page">página {source.page}</span>}
              {source.score != null && (
                <span className="source__score">score {source.score.toFixed(3)}</span>
              )}
            </div>
            <div className="source__meta">
              {source.partition && <span>partição: {source.partition}</span>}
              {source.chunk_index != null && <span>chunk #{source.chunk_index}</span>}
            </div>
            <pre className="source__content">{source.content}</pre>
          </li>
        ))}
      </ul>
    </details>
  )
}

export default ChatMessage