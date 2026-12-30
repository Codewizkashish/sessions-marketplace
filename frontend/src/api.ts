import { useInfiniteQuery } from '@tanstack/react-query'
import type { Me, Page } from './types'

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public fields: Record<string, string> = {},
  ) {
    super(message)
  }
}

export interface AuthResult { access: string; user: Me; is_new?: boolean }

// The access token lives in memory only. The refresh token is an HttpOnly
// cookie that scripts cannot read.
let accessToken: string | null = null
let onSignedOut = () => {}

export const setAccessToken = (token: string | null) => { accessToken = token }
export const setSignedOutHandler = (handler: () => void) => { onSignedOut = handler }

async function toError(response: Response): Promise<ApiError> {
  if (response.status === 429) {
    const wait = Number(response.headers.get('Retry-After'))
    return new ApiError(429, `Too many requests. Try again ${wait ? `in ${wait} seconds` : 'in a minute'}.`)
  }
  if (response.status === 413) return new ApiError(413, 'That file is too large. Images can be at most 5 MB.')
  const body: unknown = await response.json().catch(() => null)
  if (body && typeof body === 'object') {
    if ('detail' in body) return new ApiError(response.status, String([body.detail].flat()[0]))
    const fields = Object.fromEntries(
      Object.entries(body).map(([key, value]) => [key, String([value].flat()[0])]),
    )
    return new ApiError(response.status, fields.non_field_errors ?? 'Please check the highlighted fields.', fields)
  }
  return new ApiError(response.status, 'Something went wrong on our side. Please try again.')
}

async function send(path: string, method: string, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = {}
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`
  const isForm = body instanceof FormData
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json'
  try {
    return await fetch(`/api${path}`, {
      method,
      headers,
      body: isForm ? body : body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, "Can't reach the server. Check your connection and try again.")
  }
}

let refreshing: Promise<AuthResult> | null = null

/** Get a new access token. Simultaneous callers share one request. */
export function refreshSession(): Promise<AuthResult> {
  refreshing ??= (async () => {
    accessToken = null
    const response = await send('/auth/refresh/', 'POST')
    if (!response.ok) throw await toError(response)
    const result: AuthResult = await response.json()
    accessToken = result.access
    return result
  })().finally(() => { refreshing = null })
  return refreshing
}

export async function api<T = void>(path: string, method = 'GET', body?: unknown): Promise<T> {
  let response = await send(path, method, body)
  if (response.status === 401 && accessToken && !path.startsWith('/auth/')) {
    try {
      await refreshSession()
    } catch (error) {
      // Only a rejected refresh token ends the session; a network blip does not.
      if (error instanceof ApiError && error.status === 401) onSignedOut()
      throw error
    }
    response = await send(path, method, body)
  }
  if (!response.ok) throw await toError(response)
  return response.status === 204 ? (undefined as T) : response.json()
}

/** Load a paginated list, one "Load more" at a time. */
export function usePaged<T>(path: string) {
  const query = useInfiniteQuery({
    queryKey: [path],
    queryFn: ({ pageParam }) =>
      api<Page<T>>(`${path}${path.includes('?') ? '&' : '?'}page=${pageParam}`),
    initialPageParam: 1,
    getNextPageParam: (last, pages) => (last.next ? pages.length + 1 : undefined),
  })
  return { ...query, items: query.data?.pages.flatMap((page) => page.results) ?? [] }
}

export const messageOf = (error: unknown) =>
  error instanceof ApiError ? error.message : 'Something went wrong. Please try again.'
