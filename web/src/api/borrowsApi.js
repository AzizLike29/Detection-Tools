import { fetchJson } from './client.js'

function buildQueryString(statusFilter, searchQuery) {
  // Susun query string untuk permintaan API
  const queryParameters = new URLSearchParams()
  if (statusFilter) {
    queryParameters.set('status', statusFilter)
  }
  if (searchQuery) {
    queryParameters.set('search', searchQuery)
  }
  const queryText = queryParameters.toString()
  return queryText ? `?${queryText}` : ''
}

export async function fetchDashboardSummary() {
  // Ambil ringkasan dashboard dari API MySQL
  return fetchJson('/api/summary')
}

export async function fetchPersonBorrowList(statusFilter = 'semua', searchQuery = '') {
  // Ambil daftar pinjaman per orang dari API MySQL
  return fetchJson(`/api/persons${buildQueryString(statusFilter, searchQuery)}`)
}

export async function fetchToolStatusList(statusFilter = 'semua', searchQuery = '') {
  // Ambil daftar status alat dari API MySQL
  return fetchJson(`/api/tools${buildQueryString(statusFilter, searchQuery)}`)
}

export async function markToolReturned(toolId) {
  // Kirim permintaan tandai alat dikembalikan ke API MySQL
  return fetchJson(`/api/tools/${encodeURIComponent(toolId)}/return`, {
    method: 'POST',
  })
}
