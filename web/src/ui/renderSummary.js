import {
  LABEL_BORROWED,
  LABEL_OVERDUE,
  LABEL_RETURNED_TODAY,
  LABEL_UNKNOWN_FACE,
} from '../config/constants.js'

function createMetricCard(metricLabel, metricValue, emphasizeAccent = false) {
  // Buat satu kartu angka ringkasan di atas dashboard
  const cardElement = document.createElement('article')
  cardElement.className =
    'min-w-[9.5rem] flex-1 rounded-lg border border-[color:var(--color-text)]/20 bg-[color:var(--color-surface)] px-4 py-3'

  const valueClassName = emphasizeAccent
    ? 'mt-1 text-2xl font-semibold text-[color:var(--color-accent)]'
    : 'mt-1 text-2xl font-semibold text-[color:var(--color-text)]'

  cardElement.innerHTML = `
    <p class="text-sm text-[color:var(--color-text)]/80">${metricLabel}</p>
    <p class="${valueClassName}">${metricValue}</p>
  `
  return cardElement
}

export function renderSummary(summaryContainer, dashboardSummary) {
  // Render empat kartu ringkasan status peminjaman
  summaryContainer.replaceChildren()

  summaryContainer.appendChild(
    createMetricCard(LABEL_BORROWED, dashboardSummary.borrowedCount ?? 0),
  )
  summaryContainer.appendChild(
    createMetricCard(LABEL_OVERDUE, dashboardSummary.overdueCount ?? 0, true),
  )
  summaryContainer.appendChild(
    createMetricCard(LABEL_RETURNED_TODAY, dashboardSummary.returnedTodayCount ?? 0),
  )
  summaryContainer.appendChild(
    createMetricCard(LABEL_UNKNOWN_FACE, dashboardSummary.unknownFaceCount ?? 0),
  )
}
