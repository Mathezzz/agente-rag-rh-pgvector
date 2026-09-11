import { useCallback, useEffect, useState } from 'react'
import { deleteDocument, getChunks, listDocuments, uploadDocument } from '../api/client'
import type { ChunkItem, DocumentItem } from '../types'

function IngestPage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [file, setFile] = useState<File | null>(null)
  const [partition, setPartition] = useState('rh')
  const [uploading, setUploading] = useState(false)
  const [notice, setNotice] = useState<{ type: 'ok' | 'error'; text: string } | null>(null)
  const [chunksByDoc, setChunksByDoc] = useState<Record<string, ChunkItem[]>>({})
  const [expandedDoc, setExpandedDoc] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const loadDocuments = useCallback(async () => {
    try {
      setDocuments(await listDocuments())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao listar documentos.')
    }
  }, [])

  useEffect(() => {
    void loadDocuments()
  }, [loadDocuments])

  async function handleUpload() {
    if (!file) return
    setUploading(true)
    setNotice(null)
    try {
      const result = await uploadDocument(file, partition)
      setNotice({ type: 'ok', text: result.message })
      setFile(null)
      void loadDocuments()
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Falha no envio.' })
    } finally {
      setUploading(false)
    }
  }

  async function handleDelete(id: string, filename: string) {
    if (!window.confirm(`Excluir o documento "${filename}" e seus chunks?`)) return
    try {
      await deleteDocument(id)
      setDocuments((prev) => prev.filter((doc) => doc.id !== id))
      setChunksByDoc((prev) => {
        const next = { ...prev }
        delete next[id]
        return next
      })
      if (expandedDoc === id) setExpandedDoc(null)
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Falha ao excluir.' })
    }
  }

  async function toggleChunks(doc: DocumentItem) {
    if (expandedDoc === doc.id) {
      setExpandedDoc(null)
      return
    }
    setExpandedDoc(doc.id)
    if (!chunksByDoc[doc.id]) {
      try {
        const chunks = await getChunks(doc.id)
        setChunksByDoc((prev) => ({ ...prev, [doc.id]: chunks }))
      } catch (err) {
        setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Falha ao carregar chunks.' })
      }
    }
  }

  return (
    <div className="ingest">
      <section className="card upload">
        <h2>Envio de documento</h2>
        <p className="hint">Formatos aceitos: PDF, TXT e Markdown. O documento é dividido em parágrafos e indexado com busca híbrida.</p>
        <div className="upload__form">
          <label className="file-picker">
            <span>{file ? file.name : 'Escolher arquivo…'}</span>
            <input
              type="file"
              accept=".pdf,.txt,.md,.markdown"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            />
          </label>
          <input
            className="field"
            type="text"
            value={partition}
            onChange={(event) => setPartition(event.target.value)}
            placeholder="Partição (ex.: rh)"
          />
          <button onClick={() => void handleUpload()} disabled={uploading || !file}>
            {uploading ? 'Enviando…' : 'Enviar e indexar'}
          </button>
        </div>
        {notice && <div className={`notice notice--${notice.type}`}>{notice.text}</div>}
      </section>

      <section className="card">
        <h2>Documentos indexados ({documents.length})</h2>
        {documents.length === 0 ? (
          <p className="hint">Nenhum documento enviado ainda.</p>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Arquivo</th>
                <th>Partição</th>
                <th>Chunks</th>
                <th>Status</th>
                <th>Enviado em</th>
                <th>Ações</th>
              </tr>
            </thead>
            <tbody>
              {documents.map((doc) => (
                <DocumentRow
                  key={doc.id}
                  doc={doc}
                  expanded={expandedDoc === doc.id}
                  chunks={chunksByDoc[doc.id]}
                  onToggle={() => void toggleChunks(doc)}
                  onDelete={() => void handleDelete(doc.id, doc.filename)}
                />
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  )
}

interface DocumentRowProps {
  doc: DocumentItem
  expanded: boolean
  chunks?: ChunkItem[]
  onToggle: () => void
  onDelete: () => void
}

function DocumentRow({ doc, expanded, chunks, onToggle, onDelete }: DocumentRowProps) {
  return (
    <>
      <tr>
        <td>📄 {doc.filename}</td>
        <td>{doc.partition}</td>
        <td>{doc.chunk_count}</td>
        <td>
          <span className={`badge badge--${doc.status}`}>{doc.status}</span>
        </td>
        <td>{new Date(doc.uploaded_at).toLocaleString('pt-BR')}</td>
        <td>
          <button className="link-btn" onClick={onToggle}>
            {expanded ? 'Ocultar chunk' : 'Ver chunks'}
          </button>
          <button className="link-btn danger" onClick={onDelete}>
            Excluir
          </button>
        </td>
      </tr>
      {expanded && (
        <tr className="chunks-row">
          <td colSpan={6}>
            {!chunks ? (
              <p className="hint">Carregando chunks…</p>
            ) : (
              <ul className="chunks">
                {chunks.map((chunk) => (
                  <li key={chunk.id} className="chunk">
                    <div className="chunk__meta">
                      <span>chunk #{chunk.metadata.chunk_index}</span>
                      <span>parágrafo #{chunk.metadata.paragraph_index}</span>
                      {chunk.metadata.page != null && <span>página {String(chunk.metadata.page)}</span>}
                    </div>
                    <pre className="chunk__content">{chunk.content}</pre>
                  </li>
                ))}
              </ul>
            )}
          </td>
        </tr>
      )}
    </>
  )
}

export default IngestPage