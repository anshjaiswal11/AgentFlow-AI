const BASE = import.meta.env.VITE_API_BASE || ""

function getHeaders(extraHeaders: Record<string, string> = {}): Record<string, string> {
  const headers: Record<string, string> = { ...extraHeaders }
  const token = localStorage.getItem("token")
  if (token) {
    headers["Authorization"] = `Bearer ${token}`
  }
  return headers
}

function normalizePath(path: string): string {
  // If path already ends with slash or has query params, return as is
  if (path.endsWith("/") || path.includes("?")) return path
  return `${path}/`
}

export async function get(path: string) {
  const res = await fetch(`${BASE}/api/v1${normalizePath(path)}`, {
    headers: getHeaders(),
  })
  if (!res.ok) {
    const errText = await res.text()
    console.error("GET Error:", path, res.status, errText)
    throw new Error(errText)
  }
  return res.json()
}

export async function post(path: string, body?: any) {
  const res = await fetch(`${BASE}/api/v1${normalizePath(path)}`, {
    method: "POST",
    headers: getHeaders({ "Content-Type": "application/json" }),
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!res.ok) {
    const errText = await res.text()
    console.error("POST Error:", path, res.status, errText)
    throw new Error(errText)
  }
  return res.json()
}

export async function patch(path: string, body: any) {
  const res = await fetch(`${BASE}/api/v1${normalizePath(path)}`, {
    method: "PATCH",
    headers: getHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const errText = await res.text()
    console.error("PATCH Error:", path, res.status, errText)
    throw new Error(errText)
  }
  return res.json()
}

export async function del(path: string) {
  const res = await fetch(`${BASE}/api/v1${normalizePath(path)}`, {
    method: "DELETE",
    headers: getHeaders(),
  })
  if (!res.ok) {
    const errText = await res.text()
    console.error("DELETE Error:", path, res.status, errText)
    throw new Error(errText)
  }
  if (res.status === 204) return null
  return res.json().catch(() => null)
}

export function eventSource(path: string) {
  return new EventSource(`${BASE}/api/v1${normalizePath(path)}`)
}
