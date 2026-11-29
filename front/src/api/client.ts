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
}

export const apiClient = new ApiClient()
