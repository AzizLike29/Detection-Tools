// Hours before an active borrow is treated as overdue
export const OVERDUE_AFTER_HOURS = 8
// Auto-refresh dashboard from MySQL without reloading the page
export const DASHBOARD_REFRESH_MS = 5000

export const STATUS_BORROWED = 'dipinjam'
export const STATUS_OVERDUE = 'terlambat'
export const STATUS_AVAILABLE = 'tersedia'
export const STATUS_ALL = 'semua'

export const TAB_PERSON = 'orang'
export const TAB_TOOL = 'alat'

export const LABEL_APP_TITLE = 'Tool borrowing'
export const LABEL_APP_SUBTITLE = 'Admin monitor · today'
export const LABEL_BORROWED = 'Currently borrowed'
export const LABEL_OVERDUE = 'Overdue'
export const LABEL_RETURNED_TODAY = 'Returned today'
export const LABEL_UNKNOWN_FACE = 'Unrecognized'
export const LABEL_TAB_PERSON = 'People'
export const LABEL_TAB_TOOL = 'Tools'
export const LABEL_STATUS_BORROWED = 'Still borrowed'
export const LABEL_STATUS_OVERDUE = 'Overdue'
export const LABEL_STATUS_AVAILABLE = 'Available'
export const LABEL_EMPTY = 'No active borrows yet'
export const LABEL_MARK_RETURNED = 'Mark as returned'
export const LABEL_SEARCH_PLACEHOLDER = 'Search people or tools'
export const LABEL_FILTER_ALL = 'All statuses'
export const LABEL_CLOSE = 'Close'
export const LABEL_STARTED = 'Started'
export const LABEL_FACE_SCORE = 'face'
export const LABEL_DETECTION_SCORE = 'detection'
export const LABEL_NO_BORROWER = 'No borrower'
export const LABEL_READY_TO_BORROW = 'Ready to borrow'
export const LABEL_TOOLS_CARRIED = 'Tools carried'
export const LABEL_HISTORY = 'History'
export const LABEL_NO_HISTORY = 'No history yet'
export const LABEL_LOAD_ERROR =
  'Failed to load MySQL data. Make sure Flask and MySQL XAMPP are running.'
