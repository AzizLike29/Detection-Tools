export async function fetchJson(url, requestOptions = {}) {
  // Ambil respons JSON dari endpoint dengan penanganan error dasar
  const response = await fetch(url, {
    headers: {
      Accept: 'application/json',
      ...(requestOptions.headers || {}),
    },
    ...requestOptions,
  })

  if (!response.ok) {
    const error = new Error(`Permintaan gagal dengan status ${response.status}`)
    error.status = response.status
    throw error
  }

  return response.json()
}
