import {
  LABEL_EMPTY,
  LABEL_FACE_SCORE,
  LABEL_STARTED,
  LABEL_STATUS_BORROWED,
  LABEL_STATUS_OVERDUE,
  STATUS_OVERDUE,
} from '../config/constants.js'
import {
  formatConfidenceScore,
  formatDateTime,
  formatDurationFrom,
  getPersonInitials,
} from '../domain/formatters.js'

function getStatusLabel(statusValue) {
  // Map status code to English label
  if (statusValue === STATUS_OVERDUE) {
    return LABEL_STATUS_OVERDUE
  }
  return LABEL_STATUS_BORROWED
}

function getStatusClassName(statusValue) {
  // Pick status color from the official palette
  if (statusValue === STATUS_OVERDUE) {
    return 'text-[color:var(--color-accent)]'
  }
  return 'text-[color:var(--color-accent-secondary)]'
}

function createPersonAvatarMarkup(personBorrow) {
  // Prefer captured face photo; fall back to initials
  const initialsText = getPersonInitials(personBorrow.personName)
  if (personBorrow.photoUrl) {
    return `
      <img
        src="${personBorrow.photoUrl}"
        alt="${personBorrow.personName}"
        class="h-11 w-11 shrink-0 rounded-full object-cover"
      />
    `
  }
  return `
    <div class="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-[color:var(--color-background)] text-sm font-semibold text-[color:var(--color-accent)]">
      ${initialsText}
    </div>
  `
}

function createPersonBorrowCard(personBorrow, onPersonRowSelected) {
  // Build one person card with carried tools
  const cardElement = document.createElement('article')
  cardElement.className =
    'cursor-pointer rounded-lg border border-[color:var(--color-text)]/20 bg-[color:var(--color-surface)] p-4 transition hover:border-[color:var(--color-accent)]/40'
  cardElement.tabIndex = 0

  const toolNames = personBorrow.tools.map((toolItem) => toolItem.toolName).join(', ')

  cardElement.innerHTML = `
    <div class="flex items-start gap-3">
      ${createPersonAvatarMarkup(personBorrow)}
      <div class="min-w-0 flex-1">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h3 class="truncate text-base font-semibold text-[color:var(--color-text)]">${personBorrow.personName}</h3>
          <span class="text-sm ${getStatusClassName(personBorrow.status)}">${getStatusLabel(personBorrow.status)}</span>
        </div>
        <p class="mt-1 text-sm text-[color:var(--color-text)]/85">${toolNames || '-'}</p>
        <div class="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-[color:var(--color-text)]/75">
          <span>${LABEL_STARTED} ${formatDateTime(personBorrow.borrowedAt)}</span>
          <span>${formatDurationFrom(personBorrow.borrowedAt)}</span>
          <span>${LABEL_FACE_SCORE} ${formatConfidenceScore(personBorrow.faceConfidenceScore)}</span>
        </div>
      </div>
    </div>
  `

  const openPersonDetail = () => onPersonRowSelected(personBorrow.personId)
  cardElement.addEventListener('click', openPersonDetail)
  cardElement.addEventListener('keydown', (keyboardEvent) => {
    if (keyboardEvent.key === 'Enter' || keyboardEvent.key === ' ') {
      keyboardEvent.preventDefault()
      openPersonDetail()
    }
  })

  return cardElement
}

export function renderPersonTab(listContainer, personBorrowRows, onPersonRowSelected) {
  // Render people who still have borrowed tools
  listContainer.replaceChildren()

  if (!personBorrowRows.length) {
    const emptyElement = document.createElement('p')
    emptyElement.className = 'rounded-lg border border-dashed border-[color:var(--color-text)]/25 px-4 py-8 text-center text-sm'
    emptyElement.textContent = LABEL_EMPTY
    listContainer.appendChild(emptyElement)
    return
  }

  for (const personBorrow of personBorrowRows) {
    listContainer.appendChild(createPersonBorrowCard(personBorrow, onPersonRowSelected))
  }
}
