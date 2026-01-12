const API_BASE = '/api'

async function handleResponse(response) {
  if (!response.ok) {
    const error = await response.text()
    throw new Error(error || `HTTP ${response.status}`)
  }
  return response.json()
}

export async function getDocuments() {
  const response = await fetch(`${API_BASE}/documents`)
  return handleResponse(response)
}

export async function getDocument(id) {
  const response = await fetch(`${API_BASE}/documents/${id}`)
  return handleResponse(response)
}

export async function createDocument(data) {
  const response = await fetch(`${API_BASE}/documents`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  })
  return handleResponse(response)
}

export async function saveCorrections(docId, data) {
  const response = await fetch(`${API_BASE}/documents/${docId}/correct`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  })
  return handleResponse(response)
}

export async function trainModel() {
  const response = await fetch(`${API_BASE}/train`, {
    method: 'POST'
  })
  return handleResponse(response)
}

export async function getMetrics() {
  const response = await fetch(`${API_BASE}/metrics`)
  return handleResponse(response)
}

