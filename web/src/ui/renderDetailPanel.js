import {
  LABEL_CLOSE,
  LABEL_DETECTION_SCORE,
  LABEL_FACE_SCORE,
  LABEL_HISTORY,
  LABEL_MARK_RETURNED,
  LABEL_NO_HISTORY,
  LABEL_READY_TO_BORROW,
  LABEL_STARTED,
  LABEL_STATUS_AVAILABLE,
  LABEL_STATUS_BORROWED,
  LABEL_STATUS_OVERDUE,
  LABEL_TOOLS_CARRIED,
  STATUS_AVAILABLE,
  STATUS_OVERDUE,
} from '../config/constants.js'
import {
  formatConfidenceScore,
  formatDateTime,
  formatDurationFrom,
  getPersonInitials,
} from '../domain/formatters.js'

function createPhotoMarkup(photoUrl, altText, className) {
  // Render captured image when the API provides a URL
  if (!photoUrl) {
    return ''
  }
  return `<img src="${photoUrl}" alt="${altText}" class="${className}" />`
}

function createHistoryList(historyEvents, nameKey) {
  // Build event history list for the detail panel
  if (!historyEvents || historyEvents.length === 0) {
    return `<p class="text-sm text-[color:var(--color-text)]/70">${LABEL_NO_HISTORY}</p>`
  }

  const historyItems = historyEvents
    .map((historyEvent) => {
      const relatedName = historyEvent[nameKey] || '-'
      const photoMarkup = createPhotoMarkup(
        historyEvent.photoUrl,
        historyEvent.actionLabel,
        'mt-2 h-24 w-full rounded-md object-cover',
      )
      return `
        <li class="rounded-md border border-[color:var(--color-text)]/15 px-3 py-2">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-sm font-medium">${historyEvent.actionLabel} ${relatedName}</span>
            <span class="text-xs text-[color:var(--color-text)]/70">${formatDateTime(historyEvent.eventAt)}</span>
          </div>
          <p class="mt-1 text-xs text-[color:var(--color-text)]/75">score ${formatConfidenceScore(historyEvent.confidenceScore)}</p>
          ${photoMarkup}
        </li>
      `
    })
    .join('')

  return `<ul class="mt-3 space-y-2">${historyItems}</ul>`
}

export function renderDetailPanel(
  detailContainer,
  {
    activeTab,
    selectedPerson,
    selectedTool,
    onCloseDetail,
    onMarkToolReturned,
  },
) {
  // Show person or tool detail with history and confidence scores
  detailContainer.replaceChildren()

  if (!selectedPerson && !selectedTool) {
    detailContainer.classList.add('hidden')
    return
  }

  detailContainer.classList.remove('hidden')
  const panelElement = document.createElement('section')
  panelElement.className =
    'rounded-lg border border-[color:var(--color-text)]/20 bg-[color:var(--color-surface)] p-4 lg:sticky lg:top-4'

  if (activeTab === 'orang' && selectedPerson) {
    const toolLines = selectedPerson.tools
      .map(
        (toolItem) => `
          <li class="rounded-md border border-[color:var(--color-text)]/10 p-2">
            <div class="flex flex-wrap items-center justify-between gap-2 text-sm">
              <span>${toolItem.toolName}</span>
              <span class="text-[color:var(--color-text)]/70">
                ${LABEL_DETECTION_SCORE} ${formatConfidenceScore(toolItem.detectionConfidenceScore)}
              </span>
            </div>
            ${createPhotoMarkup(
              toolItem.photoUrl,
              toolItem.toolName,
              'mt-2 h-20 w-full rounded-md object-cover',
            )}
          </li>
        `,
      )
      .join('')

    const avatarMarkup = selectedPerson.photoUrl
      ? createPhotoMarkup(
          selectedPerson.photoUrl,
          selectedPerson.personName,
          'h-12 w-12 rounded-full object-cover',
        )
      : `
        <div class="flex h-12 w-12 items-center justify-center rounded-full bg-[color:var(--color-background)] text-sm font-semibold text-[color:var(--color-accent)]">
          ${getPersonInitials(selectedPerson.personName)}
        </div>
      `

    panelElement.innerHTML = `
      <div class="flex items-start justify-between gap-3">
        <div class="flex items-center gap-3">
          ${avatarMarkup}
          <div>
            <h2 class="text-lg font-semibold">${selectedPerson.personName}</h2>
            <p class="text-sm text-[color:var(--color-text)]/75">${LABEL_FACE_SCORE} ${formatConfidenceScore(selectedPerson.faceConfidenceScore)}</p>
          </div>
        </div>
        <button type="button" data-action="close-detail" class="text-sm text-[color:var(--color-text)]/80 hover:text-[color:var(--color-accent)]">${LABEL_CLOSE}</button>
      </div>
      <p class="mt-4 text-sm">${LABEL_STARTED} ${formatDateTime(selectedPerson.borrowedAt)} · ${formatDurationFrom(selectedPerson.borrowedAt)}</p>
      <p class="mt-1 text-sm ${selectedPerson.status === STATUS_OVERDUE ? 'text-[color:var(--color-accent)]' : 'text-[color:var(--color-accent-secondary)]'}">
        ${selectedPerson.status === STATUS_OVERDUE ? LABEL_STATUS_OVERDUE : LABEL_STATUS_BORROWED}
      </p>
      <h3 class="mt-5 text-sm font-semibold text-[color:var(--color-accent)]">${LABEL_TOOLS_CARRIED}</h3>
      <ul class="mt-2 space-y-2">${toolLines || '<li class="text-sm">-</li>'}</ul>
      <h3 class="mt-5 text-sm font-semibold text-[color:var(--color-accent)]">${LABEL_HISTORY}</h3>
      ${createHistoryList(selectedPerson.history, 'toolName')}
    `
  }

  if (activeTab === 'alat' && selectedTool) {
    const canMarkReturned = selectedTool.status !== STATUS_AVAILABLE
    panelElement.innerHTML = `
      <div class="flex items-start justify-between gap-3">
        <div>
          <h2 class="text-lg font-semibold">${selectedTool.toolName}</h2>
          <p class="mt-1 text-sm text-[color:var(--color-text)]/75">
            ${selectedTool.borrowerPersonName || LABEL_STATUS_AVAILABLE}
          </p>
        </div>
        <button type="button" data-action="close-detail" class="text-sm text-[color:var(--color-text)]/80 hover:text-[color:var(--color-accent)]">${LABEL_CLOSE}</button>
      </div>
      ${createPhotoMarkup(
        selectedTool.photoUrl,
        selectedTool.toolName,
        'mt-4 h-40 w-full rounded-md object-cover',
      )}
      <p class="mt-4 text-sm">
        ${
          selectedTool.status === STATUS_AVAILABLE
            ? LABEL_READY_TO_BORROW
            : `${LABEL_STARTED} ${formatDateTime(selectedTool.borrowedAt)} · ${formatDurationFrom(selectedTool.borrowedAt)}`
        }
      </p>
      <p class="mt-1 text-sm">${LABEL_DETECTION_SCORE} ${formatConfidenceScore(selectedTool.detectionConfidenceScore)}</p>
      <div class="mt-4">
        ${
          canMarkReturned
            ? `<button type="button" data-action="mark-returned" class="rounded-md border border-[color:var(--color-accent)] px-3 py-2 text-sm text-[color:var(--color-accent)] hover:bg-[color:var(--color-accent)]/10">${LABEL_MARK_RETURNED}</button>`
            : ''
        }
      </div>
      <h3 class="mt-5 text-sm font-semibold text-[color:var(--color-accent)]">${LABEL_HISTORY}</h3>
      ${createHistoryList(selectedTool.history, 'personName')}
    `
  }

  detailContainer.appendChild(panelElement)

  const closeButton = panelElement.querySelector('[data-action="close-detail"]')
  if (closeButton) {
    closeButton.addEventListener('click', onCloseDetail)
  }

  const markReturnedButton = panelElement.querySelector('[data-action="mark-returned"]')
  if (markReturnedButton && selectedTool) {
    markReturnedButton.addEventListener('click', () => onMarkToolReturned(selectedTool.toolId))
  }
}
