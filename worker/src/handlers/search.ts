import type { Env, SearchRequest } from '../types'
import { jsonResponse } from '../utils/response'

const SEMANTIC_SCORE_THRESHOLD = 0.5

interface AiSearchChunk {
  text?: string
  score?: number
  item?: {
    key?: string
    metadata?: Record<string, unknown>
  }
}

interface AiSearchResult {
  chunks?: AiSearchChunk[]
}

function metaText(metadata: Record<string, unknown> | undefined, key: string): string {
  const value = metadata?.[key]
  return typeof value === 'string' ? value.trim() : ''
}

export async function handleSearch(
  request: Request,
  env: Env,
  cors: Record<string, string>,
): Promise<Response> {
  let body: SearchRequest
  try {
    body = await request.json()
  } catch {
    return jsonResponse({ error: 'Invalid JSON' }, 400, cors)
  }

  const query = body.query?.trim() ?? ''
  if (!query) {
    return jsonResponse({ error: 'Missing query' }, 400, cors)
  }

  const mode = body.mode === 'keyword' ? 'keyword' : 'vector'
  if (!env.PTB_SEARCH) {
    return jsonResponse({ error: 'Search binding missing' }, 503, cors)
  }

  const results = (await env.PTB_SEARCH.search({
    query,
    ai_search_options: {
      retrieval: {
        retrieval_type: mode,
        max_num_results: 8,
      },
    },
  })) as AiSearchResult

  const hits = (results.chunks ?? [])
    .map((chunk) => {
      const metadata = chunk.item?.metadata
      const url = metaText(metadata, 'url')
      const title = metaText(metadata, 'title') || chunk.item?.key || ''
      const score = typeof chunk.score === 'number' ? chunk.score : 0
      return {
        url,
        title,
        text: (chunk.text ?? '').trim(),
        score,
        lowScore: mode === 'vector' && score < SEMANTIC_SCORE_THRESHOLD,
      }
    })
    .filter((hit) => hit.url && hit.title)

  return jsonResponse({ hits }, 200, cors)
}
