const BASE = import.meta.env.VITE_API_BASE || ""
export async function get(path: string) {
  const res = await fetch(`${BASE}/api/v1${path}`)
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}
export async function post(path: string, body?: any) {
  const res = await fetch(`${BASE}/api/v1${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}
export async function patch(path: string, body: any) {
  const res = await fetch(`${BASE}/api/v1${path}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}
export function eventSource(path: string) {
  return new EventSource(`${BASE}/api/v1${path}`)
}
