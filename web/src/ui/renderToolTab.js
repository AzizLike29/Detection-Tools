import {
  LABEL_DETECTION_SCORE,
  LABEL_EMPTY,
  LABEL_NO_BORROWER,
  LABEL_READY_TO_BORROW,
  LABEL_STATUS_AVAILABLE,
  LABEL_STATUS_BORROWED,
  LABEL_STATUS_OVERDUE,
  STATUS_AVAILABLE,
  STATUS_OVERDUE,
} from '../config/constants.js'
import {
  formatConfidenceScore,
  formatDateTime,
  formatDurationFrom,
} from '../domain/formatters.js'

function getStatusLabel(statusValue) {
  // Map tool status code to English label
  if (statusValue === STATUS_OVERDUE) {
    return LABEL_STATUS_OVERDUE
  }
  if (statusValue === STATUS_AVAILABLE) {
    return LABEL_STATUS_AVAILABLE
  }
  return LABEL_STATUS_BORROWED
}

function getStatusClassName(statusValue) {
  // Pick tool status color from the palette
  if (statusValue === STATUS_OVERDUE) {
    return 'text-[color:var(--color-accent)]'
  }
  if (statusValue === STATUS_AVAILABLE) {
    return 'text-[color:var(--color-text)]/70'
  }
  return 'text-[color:var(--color-accent-secondary)]'
}

function createToolPhotoMarkup(toolStatus) {
  // Show borrow capture when available
  if (!toolStatus.photoUrl) {
    return ''
  }
  return `
    <img
      src="${toolStatus.photoUrl}"
      alt="${toolStatus.toolName}"
      class="mt-3 h-28 w-full rounded-md object-cover"
    />
  `
}

function createToolStatusCard(toolStatus, onToolRowSelected) {
  // Build one tool card with borrower and detection score
  const cardElement = document.createElement('article')
  cardElement.className =
    'cursor-pointer rounded-lg border border-[color:var(--color-text)]/20 bg-[color:var(--color-surface)] p-4 transition hover:border-[color:var(--color-accent)]/40'
  cardElement.tabIndex = 0

  const borrowerText = toolStatus.borrowerPersonName || LABEL_NO_BORROWER
  const borrowedInfo =
    toolStatus.status === STATUS_AVAILABLE
      ? LABEL_READY_TO_BORROW
      : `${formatDateTime(toolStatus.borrowedAt)} · ${formatDurationFrom(toolStatus.borrowedAt)}`

  cardElement.innerHTML = `
    <div class="flex flex-wrap items-start justify-between gap-2">
      <div>
        <h3 class="text-base font-semibold text-[color:var(--color-text)]">${toolStatus.toolName}</h3>
        <p class="mt-1 text-sm text-[color:var(--color-text)]/85">${borrowerText}</p>
      </div>
      <span class="text-sm ${getStatusClassName(toolStatus.status)}">${getStatusLabel(toolStatus.status)}</span>
    </div>
    ${createToolPhotoMarkup(toolStatus)}
    <div class="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-[color:var(--color-text)]/75">
      <span>${borrowedInfo}</span>
      <span>${LABEL_DETECTION_SCORE} ${formatConfidenceScore(toolStatus.detectionConfidenceScore)}</span>
    </div>
  `

  const openToolDetail = () => onToolRowSelected(toolStatus.toolId)
  cardElement.addEventListener('click', openToolDetail)
  cardElement.addEventListener('keydown', (keyboardEvent) => {
    if (keyboardEvent.key === 'Enter' || keyboardEvent.key === ' ') {
      keyboardEvent.preventDefault()
      openToolDetail()
    }
  })

  return cardElement
}

export function renderToolTab(listContainer, toolStatusRows, onToolRowSelected) {
  // Render tool status list in the Tools tab
  listContainer.replaceChildren()

  if (!toolStatusRows.length) {
    const emptyElement = document.createElement('p')
    emptyElement.className = 'rounded-lg border border-dashed border-[color:var(--color-text)]/25 px-4 py-8 text-center text-sm'
    emptyElement.textContent = LABEL_EMPTY
    listContainer.appendChild(emptyElement)
    return
  }

  for (const toolStatus of toolStatusRows) {
    listContainer.appendChild(createToolStatusCard(toolStatus, onToolRowSelected))
  }
}
