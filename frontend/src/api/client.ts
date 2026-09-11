import type {
  ChatResponse,
  ChunkItem,
  DocumentItem,
  IngestResponse,
} from '../types'

const BASE_URL = '/api'

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${url}`, options)
  if (!response.ok) {
    let detail = response.statusText
    try {
      const body = await response.json()
      detail = body.detail ?? detail
    } catch {
      // corpo não é JSON; mantém o texto padrão
    }
    throw new Error(detail)
  }
  return (await response.json()) as T
}

export async function sendChat(message: string): Promise<ChatResponse> {
  return request<ChatResponse>('/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message }),
  })
}

export async function uploadDocument(file: File, partition: string): Promise<IngestResponse> {
  const form = new FormData()
  form.append('file', file)
  form.append('partition', partition)
  return request<IngestResponse>('/ingest', {
    method: 'POST',
    body: form,
  })
}

export async function listDocuments(): Promise<DocumentItem[]> {
  return request<DocumentItem[]>('/documents')
}

export async function deleteDocument(id: string): Promise<{ message: string }> {
  return request<{ message: string }>(`/documents/${id}`, { method: 'DELETE' })
}

export async function getChunks(id: string): Promise<ChunkItem[]> {
  return request<ChunkItem[]>(`/documents/${id}/chunks`)
}