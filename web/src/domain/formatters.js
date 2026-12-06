export function formatConfidenceScore(confidenceScore) {
  // Kembalikan tanda kosong jika skor tidak tersedia
  if (confidenceScore === null || confidenceScore === undefined) {
    return '-'
  }
  return Number(confidenceScore).toFixed(2)
}

export function formatDateTime(dateTimeValue) {
  // Format tanggal dan jam untuk tampilan daftar
  if (!dateTimeValue) {
    return '-'
  }

  const dateObject = new Date(dateTimeValue)
  if (Number.isNaN(dateObject.getTime())) {
    return '-'
  }

  const dayText = String(dateObject.getDate()).padStart(2, '0')
  const monthText = String(dateObject.getMonth() + 1).padStart(2, '0')
  const yearText = dateObject.getFullYear()
  const hourText = String(dateObject.getHours()).padStart(2, '0')
  const minuteText = String(dateObject.getMinutes()).padStart(2, '0')
  return `${dayText}/${monthText}/${yearText} ${hourText}.${minuteText}`
}

export function formatDurationFrom(startDateTime, now = new Date()) {
  // Ubah selisih waktu menjadi teks jam atau menit
  if (!startDateTime) {
    return '-'
  }

  const startDate = new Date(startDateTime)
  if (Number.isNaN(startDate.getTime())) {
    return '-'
  }

  const elapsedMinutes = Math.max(0, Math.floor((now - startDate) / (1000 * 60)))
  if (elapsedMinutes < 60) {
    return `${elapsedMinutes} min`
  }

  const elapsedHours = Math.floor(elapsedMinutes / 60)
  const remainMinutes = elapsedMinutes % 60
  if (remainMinutes === 0) {
    return `${elapsedHours} hr`
  }
  return `${elapsedHours} hr ${remainMinutes} min`
}

export function getPersonInitials(personName) {
  // Ambil inisial dari nama orang untuk avatar teks
  if (!personName) {
    return '?'
  }

  const nameParts = String(personName).trim().split(/\s+/).filter(Boolean)
  if (nameParts.length === 1) {
    return nameParts[0].slice(0, 2).toUpperCase()
  }
  return `${nameParts[0][0]}${nameParts[1][0]}`.toUpperCase()
}
