export interface Env {
  GEMINI_API_KEY: string
  GEMINI_MODEL: string
  EMBEDDING_MODEL: string
  EMBEDDING_DIMENSIONS: string
  SITE_ORIGIN: string
  PTB_SEARCH: {
    search(input: {
      query?: string
      messages?: { role: string; content: string }[]
      ai_search_options?: {
        retrieval?: {
          retrieval_type?: 'vector' | 'keyword' | 'hybrid'
          max_num_results?: number
        }
      }
    }): Promise<unknown>
  }
}

export interface ExpandRequest {
  text: string
}

export interface EmbedRequest {
  text?: string
  texts?: string[]
}

export interface ChatRequest {
  question: string
  context: ChatContext[]
}

export interface SearchRequest {
  query?: string
  mode?: 'keyword' | 'semantic'
}

export interface ChatContext {
  title: string
  url: string
  breadcrumb: string
  text: string
}

export interface GeminiGenerateResponse {
  candidates?: {
    content?: {
      parts?: { text?: string }[]
    }
  }[]
}

export interface GeminiEmbedResponse {
  embedding: { values: number[] }
}

export interface GeminiBatchEmbedResponse {
  embeddings: { values: number[] }[]
}
