export class ApiError extends Error {
  readonly status?: number
  readonly responseBody?: unknown

  constructor(
    message: string,
    status?: number,
    responseBody?: unknown,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.responseBody = responseBody
  }
}

function getErrorMessage(body: unknown, status: number): string {
  if (typeof body === 'string' && body.trim()) {
    return body
  }

  if (body && typeof body === 'object') {
    const detail = 'detail' in body ? body.detail : 'message' in body ? body.message : undefined
    if (typeof detail === 'string') {
      return detail
    }
    if (detail !== undefined) {
      return JSON.stringify(detail)
    }
  }

  return `Request failed with status ${status}`
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const baseUrl = import.meta.env.VITE_API_BASE_URL?.trim().replace(/\/+$/, '')
  if (!baseUrl) {
    throw new ApiError('VITE_API_BASE_URL is not configured')
  }

  const requestPath = path.replace(/^\/+/, '')
  const headers = new Headers(options.headers)
  headers.set('Accept', 'application/json')

  let response: Response
  try {
    response = await fetch(`${baseUrl}/${requestPath}`, {
      ...options,
      headers,
    })
  } catch (error) {
    const details = error instanceof Error ? `: ${error.message}` : ''
    throw new ApiError(`Network request failed${details}`)
  }

  let responseText: string
  try {
    responseText = await response.text()
  } catch (error) {
    const details = error instanceof Error ? `: ${error.message}` : ''
    throw new ApiError(
      `Failed to read API response${details}`,
      response.status,
    )
  }

  if (response.status === 204) {
    return undefined as T
  }

  let responseBody: unknown
  if (responseText) {
    try {
      responseBody = JSON.parse(responseText)
    } catch {
      if (response.ok) {
        throw new ApiError(
          'API returned an invalid JSON response',
          response.status,
          responseText,
        )
      }
      responseBody = responseText
    }
  } else if (response.ok) {
    throw new ApiError('API returned an empty response body', response.status)
  }

  if (!response.ok) {
    throw new ApiError(
      getErrorMessage(responseBody, response.status),
      response.status,
      responseBody,
    )
  }

  return responseBody as T
}
