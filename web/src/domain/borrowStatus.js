import {
  OVERDUE_AFTER_HOURS,
  STATUS_AVAILABLE,
  STATUS_BORROWED,
  STATUS_OVERDUE,
} from '../config/constants.js'

export function resolveBorrowStatus(borrowedAt, overdueAfterHours = OVERDUE_AFTER_HOURS, now = new Date()) {
  // Hitung lama pinjam dalam jam lalu tentukan status
  if (!borrowedAt) {
    return STATUS_AVAILABLE
  }

  const elapsedHours = (now - new Date(borrowedAt)) / (1000 * 60 * 60)
  if (elapsedHours >= overdueAfterHours) {
    return STATUS_OVERDUE
  }
  return STATUS_BORROWED
}

export function sortOverdueFirst(rows, getStatus = (row) => row.status) {
  // Urutkan baris terlambat ke posisi paling atas
  return [...rows].sort((leftRow, rightRow) => {
    const leftIsOverdue = getStatus(leftRow) === STATUS_OVERDUE ? 0 : 1
    const rightIsOverdue = getStatus(rightRow) === STATUS_OVERDUE ? 0 : 1
    return leftIsOverdue - rightIsOverdue
  })
}

export function matchesStatusFilter(statusValue, statusFilter) {
  // Cocokkan filter status dengan nilai status baris
  if (!statusFilter || statusFilter === 'semua') {
    return true
  }
  return statusValue === statusFilter
}

export function matchesSearchQuery(searchTarget, searchQuery) {
  // Cocokkan teks pencarian tanpa membedakan huruf besar kecil
  if (!searchQuery) {
    return true
  }
  return String(searchTarget).toLowerCase().includes(String(searchQuery).toLowerCase())
}
