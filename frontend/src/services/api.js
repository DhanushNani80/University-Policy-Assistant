/**
 * API service for communicating with the FastAPI backend.
 */

const API_BASE = '/api';

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error(`Health check failed: ${res.statusText}`);
  return res.json();
}

export async function fetchDocuments() {
  const res = await fetch(`${API_BASE}/documents`);
  if (!res.ok) throw new Error(`Failed to fetch documents: ${res.statusText}`);
  return res.json();
}

export async function fetchDocumentStatus(documentId) {
  const res = await fetch(`${API_BASE}/documents/${documentId}/status`);
  if (!res.ok) throw new Error(`Failed to fetch document status: ${res.statusText}`);
  return res.json();
}

export async function uploadDocument(file) {
  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${API_BASE}/documents/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || `Upload failed with status ${res.status}`);
  }
  return res.json();
}

export async function reprocessDocument(documentId) {
  const res = await fetch(`${API_BASE}/documents/${documentId}/reprocess`, {
    method: 'POST',
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || `Reprocess failed: ${res.statusText}`);
  }
  return res.json();
}

export async function deleteDocument(documentId) {
  const res = await fetch(`${API_BASE}/documents/${documentId}`, {
    method: 'DELETE',
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || `Delete failed: ${res.statusText}`);
  }
  return res.json();
}

export async function askQuestion(question, sessionId = null, topK = null) {
  const payload = { question };
  if (sessionId) payload.session_id = sessionId;
  if (topK) payload.top_k = topK;

  const res = await fetch(`${API_BASE}/chat/ask`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || `Chat request failed with status ${res.status}`);
  }
  return res.json();
}

export function getPageImageUrl(documentId, pageNumber) {
  return `${API_BASE}/documents/${documentId}/pages/${pageNumber}`;
}

export function getPdfDownloadUrl(documentId) {
  return `${API_BASE}/documents/${documentId}/pages/1?download=true`;
}
