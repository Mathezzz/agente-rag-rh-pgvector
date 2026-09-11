# Agente RAG de RH

Agente de Recursos Humanos baseado em **Deep Agents** (LangChain) que responde perguntas
exclusivamente com base em documentos de RH enviados pela equipe. O pipeline de ingestão
divide cada documento em **parágrafos**, gera **embeddings** e indexa tudo para **busca híbrida**
(vetorial + textual) no PostgreSQL com pgvector.

---

## Funcionalidades

- **Chat** com agente Deep Agents (LangChain) que invoca a ferramenta de busca e responde
  citando as fontes — cada resposta mostra um **dropdown com os trechos recuperados pelo retriever**.
- **Ingestão e gestão** de documentos: envio de PDF, TXT e Markdown, divisão por parágrafos,
  metadados por chunk (nome do arquivo, partição, página, índices, data), listagem e exclusão.
- **Busca híbrida**: RRF (Reciprocal Rank Fusion) combinando cosseno (pgvector) e `ts_rank`
  (full-text em espanhol sem acentuação).
- **Docker**: backend (FastAPI), frontend (React/Vite) e banco (pgvector) em containers com
  **rede interna** — o banco não é exposto ao host.

---

## Arquitetura

```
┌────────────────────────── rede interna "rag-net" ──────────────────────────┐
│                                                                            │
│  frontend (nginx:80) ──proxy /api──▶ backend (uvicorn:8000) ──▶ db (pg16) │
│       ▲                                     │                  ▲           │
│       │ porta 3000 (host)             porta 8000 (host)     (não exposto) │
│                                       volume uploads                      │
└────────────────────────────────────────────────────────────────────────────┘
```

| Serviço   | Imagem            | Porta no host | Observação                          |
|-----------|-------------------|---------------|--------------------------------------|
| `db`      | `pgvector/pgvector:pg16` | —      | Acesso apenas pela rede interna      |
| `backend` | Python 3.12       | `8000`        | API FastAPI + agente                |
| `frontend`| Node 20 → nginx   | `3000`        | SPA React + proxy `/api`            |

---

## Pré-requisitos

- Docker com Docker Compose (v2)
- Uma chave de API do [OpenRouter](https://openrouter.ai/keys)

## Como executar

1. Crie o arquivo de ambiente a partir do exemplo:

   ```bash
   cp .env.example .env
   ```

2. Edite o `.env` e preencha a chave:

   ```
   OPENROUTER_API_KEY=sk-or-v1-...
   ```

3. Suba a stack:

   ```bash
   docker compose up --build
   ```

4. Acesse:

   - Frontend (chat + ingestão): http://localhost:3000
   - Documentação da API (Swagger): http://localhost:8000/docs

> Para mudar a porta no host, edite `BACKEND_PORT` / `FRONTEND_PORT` no `.env`.

### Uso rápido

1. Na aba **Ingestão / Gestão**, envie um PDF ou `.txt`/`.md` (opcionalmente informe uma
   partição, ex.: `rh`).
2. Confira os chunks gerados (botão "Ver chunks").
3. Na aba **Chat**, faça uma pergunta de RH (ex.: *"Quantos dias de férias o colaborador
   tem direito?"*).
4. Expanda o dropdown **"Fontes recuperadas pelo retriever"** para visualizar os trechos usados
   na resposta, com arquivo, página e score.

---

## Configuração

Variáveis principais (ver `.env.example`):

| Variável | Padrão | Descrição |
|---|---|---|
| `OPENROUTER_API_KEY` | — | Chave da API OpenRouter (obrigatória) |
| `LLM_MODEL` | `google/gemini-2.0-flash` | Modelo de linguagem do agente |
| `EMBEDDING_MODEL` | `google/gemini-embedding-001` | Modelo de embedding |
| `EMBEDDING_DIM` | `768` | Dimensão dos vetores (**deve** bater com o modelo) |
| `POSTGRES_USER/PASSWORD/DB` | `rag/rag/rag` | Credenciais do banco |
| `TOP_K` | `6` | Chunks retornados pelo retriever |
| `PARTITION_DEFAULT` | `rh` | Partição aplicada quando não informada |

> **Importante:** ao trocar o modelo de embedding, `EMBEDDING_DIM` precisa refletir a dimensão
> de saída dele (ex.: `text-embedding-3-small` → `1536`). Como a coluna de vetores é criada no
> primeiro boot, uma alteração posterior exige recriar o volume (`docker compose down -v`).

---

## API

| Método | Rota | Descrição |
|---|---|---|
| `POST` | `/api/chat` | Envia mensagem ao agente → `{ answer, sources }` |
| `POST` | `/api/ingest` | Upload de documento (multipart: `file`, `partition`) |
| `GET` | `/api/documents` | Lista documentos indexados |
| `DELETE` | `/api/documents/{id}` | Exclui documento e seus chunks |
| `GET` | `/api/documents/{id}/chunks` | Lista chunks de um documento |
| `GET` | `/api/health` | Status do backend |

---

## Como funciona a ingestão

1. O arquivo é salvo no volume `uploads`.
2. O texto é extraído por página (PDF) ou integralmente (TXT/MD).
3. Cada página é dividida em **parágrafos** (`splitter`): quebra por linhas em branco, funde
   fragmentos pequenos e quebra parágrafos longos por frases.
4. Cada parágrafo vira um **chunk** com metadados:

```json
{
  "filename": "politica-de-ferias.pdf",
  "partition": "rh",
  "content_type": "pdf",
  "page": 3,
  "total_pages": 12,
  "chunk_index": 14,
  "paragraph_index": 2,
  "uploaded_at": "2026-09-10T12:00:00",
  "doc_id": "uuid-do-documento"
}
```

5. Os embeddings são gerados via OpenRouter e os chunks persistidos em `chunks`
   (`embedding vector(768)`, `search_vector tsvector`).

## Como funciona a busca híbrida

O retriever executa uma consulta com duas pernas:

- **Vetorial**: `embedding <=> vetor_da_pergunta` (distância de cosseno, índice HNSW).
- **Textual**: `ts_rank(search_vector, plainto_tsquery('spanish_unaccent', pergunta))`
  (configuração espanhola sem acentuação, índice GIN).

Os rankings são mesclados com **RRF** (`1/(k + rank)`), devolvendo o `top_k` chunks.
A partição pode ser usada como filtro futuro sem alterar a estrutura.

---

## Estrutura do projeto

```
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py            # FastAPI, CORS, lifespan (schema)
│   │   ├── config.py          # Configurações via env
│   │   ├── db.py              # Pool de conexões + init do schema
│   │   ├── repository.py      # Queries de documentos/chunks
│   │   ├── schemas.py         # Models Pydantic de entrada/saída
│   │   ├── ingestion/         # loader, splitter, embedder, service
│   │   ├── rag/               # retriever híbrido, tool de busca, agente
│   │   └── api/               # rotas de ingestão e chat
│   └── tests/                 # testes pytest
├── frontend/
│   ├── Dockerfile             # build Vite + nginx
│   ├── nginx.conf             # SPA + proxy /api → backend
│   └── src/                   # React (Chat e Ingestão)
└── data/uploads/              # volume de arquivos enviados
```

---

## Testes

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
PYTHONPATH=. pytest -q
```

> Os testes atuais cobrem o divisor de parágrafos. Para testes de integração é preciso do
> banco e da chave OpenRouter.

---

## Considerações

- O banco **não possui porta publicada** no host — a comunicação acontece apenas na rede
  interna `rag-net` (requisito do projeto).
- Cada requisição de chat monta um agente com uma instância própria da ferramenta, o que
  garante que as **fontes exibidas sejam exclusivas daquela resposta**.
- O agente é instruído a responder **somente** com o conteúdo recuperado e a citar as fontes.
- Streaming (SSE) do agente pode ser adicionado futuramente via `astream()` do Deep Agents.