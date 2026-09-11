import { useState } from 'react'
import { sendChat } from '../api/client'
import ChatMessage from '../components/ChatMessage'
import type { ChatResponse, Source } from '../types'

interface MessageItem {
  id: number
  role: 'user' | 'assistant'
  content: string
  sources?: Source[]
  error?: boolean
}

function ChatPage() {
  const [messages, setMessages] = useState<MessageItem[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSend() {
    const message = input.trim()
    if (!message || loading) return

    const userMessage: MessageItem = { id: Date.now(), role: 'user', content: message }
    setMessages((prev) => [...prev, userMessage])
    setInput('')
    setLoading(true)
    setError(null)

    try {
      const response: ChatResponse = await sendChat(message)
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: 'assistant',
          content: response.answer,
          sources: response.sources,
        },
      ])
    } catch (err) {
      const detail = err instanceof Error ? err.message : 'Erro desconhecido'
      setError(detail)
      setMessages((prev) => [
        ...prev,
        { id: Date.now() + 1, role: 'assistant', content: `Erro ao processar a mensagem: ${detail}`, error: true },
      ])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="chat">
      <div className="chat__messages">
        {messages.length === 0 && (
          <div className="chat__empty">
            <h2>Assistente de RH</h2>
            <p>
              Pergunte sobre políticas, benefícios, férias, licenças e processos de RH.
              As respostas são baseadas nos documentos enviados na página de ingestão.
            </p>
          </div>
        )}
        {messages.map((message) => (
          <ChatMessage key={message.id} role={message.role} content={message.content} sources={message.sources} />
        ))}
        {loading && (
          <div className="message message--assistant">
            <div className="message__bubble">
              <div className="message__role">Assistente de RH</div>
              <div className="message__content">
                <span className="typing">Buscando na documentação…</span>
              </div>
            </div>
          </div>
        )}
      </div>
      <div className="chat__composer">
        <textarea
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey) {
              event.preventDefault()
              void handleSend()
            }
          }}
          placeholder="Ex.: Quantos dias de férias um colaborador tem direito?"
          rows={2}
          disabled={loading}
        />
        <button onClick={() => void handleSend()} disabled={loading || !input.trim()}>
          Enviar
        </button>
      </div>
    </div>
  )
}

export default ChatPage