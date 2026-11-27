export interface ApiResponse<T = any> {
  success: boolean
  message?: string
  data: T
  error_code?: string
  details?: any
}

function getAuthHeader(): Record<string, string> {
  const token = localStorage.getItem("campusdrive_token")
  if (token) {
    return { Authorization: `Bearer ${token}` }
  }
  return {}
}

export async function apiRequest<T = any>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData
  const headers: Record<string, string> = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...getAuthHeader(),
    ...((options.headers as Record<string, string>) || {}),
  }

  const url = endpoint.startsWith("http")
    ? endpoint
    : endpoint.startsWith("/api")
    ? endpoint
    : `/api/v1${endpoint.startsWith("/") ? endpoint : `/${endpoint}`}`

  const response = await fetch(url, {
    ...options,
    headers,
  })

  const text = await response.text()
  let json: any = null
  try {
    json = text ? JSON.parse(text) : null
  } catch {
    json = null
  }

  if (!response.ok) {
    if (response.status === 502 || response.status === 503 || response.status === 504 || !json) {
      throw new Error(`Unable to reach server (${response.status}). Please verify that the backend is running.`)
    }
    let errorMsg = json.error?.message || json.message || json.detail || `HTTP Error ${response.status}`
    if (json.error?.details && Array.isArray(json.error.details) && json.error.details.length > 0) {
      const detailStr = json.error.details.map((d: any) => `${d.field}: ${d.issue}`).join("; ")
      errorMsg = `${errorMsg} (${detailStr})`
    }
    throw new Error(errorMsg)
  }

  if (!json) {
    return {} as T
  }

  return json.data !== undefined ? json.data : (json as unknown as T)
}

export const api = {
  get: <T = any>(endpoint: string, options?: RequestInit) =>
    apiRequest<T>(endpoint, { method: "GET", ...options }),
  post: <T = any>(endpoint: string, data?: any, options?: RequestInit) =>
    apiRequest<T>(endpoint, {
      method: "POST",
      body: data instanceof FormData ? data : data !== undefined ? JSON.stringify(data) : undefined,
      ...options,
    }),
  put: <T = any>(endpoint: string, data?: any, options?: RequestInit) =>
    apiRequest<T>(endpoint, {
      method: "PUT",
      body: data !== undefined ? JSON.stringify(data) : undefined,
      ...options,
    }),
  delete: <T = any>(endpoint: string, options?: RequestInit) =>
    apiRequest<T>(endpoint, { method: "DELETE", ...options }),
}