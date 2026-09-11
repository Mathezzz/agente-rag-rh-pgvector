export interface Source {
  content: string
  filename?: string | null
  partition?: string | null
  page?: number | null
  chunk_index?: number | null
  paragraph_index?: number | null
  score?: number | null
}

export interface ChatResponse {
  answer: string
  sources: Source[]
}

export interface DocumentItem {
  id: string
  filename: string
  partition: string
  content_type: string
  status: string
  chunk_count: number
  uploaded_at: string
}

export interface ChunkItem {
  id: string
  content: string
  metadata: Record<string, unknown>
}

export interface IngestResponse {
  document: DocumentItem
  message: string
}