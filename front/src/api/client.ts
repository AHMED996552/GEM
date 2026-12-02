// Centralized API client placeholder
export interface ApiClientConfig {
  baseUrl: string
  timeoutMs?: number
}

export class ApiClient {
  private baseUrl: string

  constructor(config: ApiClientConfig = { baseUrl: '/api' }) {
    this.baseUrl = config.baseUrl
  }

  async get<T>(path: string): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`)
    if (!response.ok) {
      throw new Error(`API error: ${response.statusText}`)
    }
    return response.json() as Promise<T>
  }

  async post<T>(path: string, body: unknown, headers: HeadersInit = {}): Promise<T> {
    const requestHeaders = new Headers(headers)
    requestHeaders.set('Content-Type', 'application/json')
    const response = await fetch(`${this.baseUrl}${path}`, {
      method: 'POST',
      headers: requestHeaders,
      body: JSON.stringify(body),
    })
    return response.json() as Promise<T>
  }
}

export const apiClient = new ApiClient()
