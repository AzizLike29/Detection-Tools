import {
  DASHBOARD_REFRESH_MS,
  LABEL_APP_SUBTITLE,
  LABEL_APP_TITLE,
  LABEL_FILTER_ALL,
  LABEL_LOAD_ERROR,
  LABEL_SEARCH_PLACEHOLDER,
  LABEL_STATUS_AVAILABLE,
  LABEL_STATUS_BORROWED,
  LABEL_STATUS_OVERDUE,
  LABEL_TAB_PERSON,
  LABEL_TAB_TOOL,
  STATUS_ALL,
  STATUS_AVAILABLE,
  STATUS_BORROWED,
  STATUS_OVERDUE,
  TAB_PERSON,
  TAB_TOOL,
} from '../config/constants.js'
import {
  fetchDashboardSummary,
  fetchPersonBorrowList,
  fetchToolStatusList,
  markToolReturned,
} from '../api/borrowsApi.js'
import { bindSearchAndFilter } from '../ui/bindSearchAndFilter.js'
import { renderDetailPanel } from '../ui/renderDetailPanel.js'
import { renderPersonTab } from '../ui/renderPersonTab.js'
import { renderSummary } from '../ui/renderSummary.js'
import { renderToolTab } from '../ui/renderToolTab.js'

const dashboardState = {
  activeTab: TAB_PERSON,
  searchQuery: '',
  statusFilter: STATUS_ALL,
  personBorrowRows: [],
  toolStatusRows: [],
  selectedPersonId: null,
  selectedToolId: null,
  loadErrorMessage: '',
  dashboardSummary: {
    borrowedCount: 0,
    overdueCount: 0,
    returnedTodayCount: 0,
    unknownFaceCount: 0,
  },
}

function createDashboardShell(rootElement) {
  // Bangun kerangka HTML utama dashboard admin
  rootElement.innerHTML = `
    <div class="mx-auto min-h-screen max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
      <header class="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 class="text-2xl font-semibold text-[color:var(--color-accent)] sm:text-3xl">${LABEL_APP_TITLE}</h1>
          <p class="mt-1 text-sm text-[color:var(--color-text)]/75">${LABEL_APP_SUBTITLE}</p>
        </div>
      </header>

      <p id="load-error" class="mt-4 hidden rounded-md border border-[color:var(--color-accent)]/40 bg-[color:var(--color-surface)] px-3 py-2 text-sm text-[color:var(--color-accent)]"></p>

      <section id="summary-section" class="mt-6 flex gap-3 overflow-x-auto pb-1 sm:grid sm:grid-cols-2 sm:overflow-visible lg:grid-cols-4"></section>

      <section class="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div class="flex gap-2 border-b border-[color:var(--color-text)]/20">
          <button type="button" data-tab="${TAB_PERSON}" class="tab-button px-3 py-2 text-sm">${LABEL_TAB_PERSON}</button>
          <button type="button" data-tab="${TAB_TOOL}" class="tab-button px-3 py-2 text-sm">${LABEL_TAB_TOOL}</button>
        </div>
        <div class="flex flex-col gap-2 sm:flex-row">
          <input
            id="search-input"
            type="search"
            placeholder="${LABEL_SEARCH_PLACEHOLDER}"
            class="w-full rounded-md border border-[color:var(--color-text)]/25 bg-[color:var(--color-surface)] px-3 py-2 text-sm outline-none focus:border-[color:var(--color-accent)] sm:w-64"
          />
          <select
            id="status-filter"
            class="rounded-md border border-[color:var(--color-text)]/25 bg-[color:var(--color-surface)] px-3 py-2 text-sm outline-none focus:border-[color:var(--color-accent)]"
          >
            <option value="${STATUS_ALL}">${LABEL_FILTER_ALL}</option>
            <option value="${STATUS_BORROWED}">${LABEL_STATUS_BORROWED}</option>
            <option value="${STATUS_OVERDUE}">${LABEL_STATUS_OVERDUE}</option>
            <option value="${STATUS_AVAILABLE}">${LABEL_STATUS_AVAILABLE}</option>
          </select>
        </div>
      </section>

      <section class="mt-6 grid gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(18rem,0.9fr)]">
        <div id="list-section" class="space-y-3"></div>
        <aside id="detail-section" class="hidden"></aside>
      </section>
    </div>
  `
}

function updateTabButtonStyles() {
  // Perbarui gaya tombol tab aktif dan tidak aktif
  const tabButtons = document.querySelectorAll('.tab-button')
  for (const tabButton of tabButtons) {
    const isActive = tabButton.dataset.tab === dashboardState.activeTab
    tabButton.className = isActive
      ? 'tab-button border-b-2 border-[color:var(--color-accent)] px-3 py-2 text-sm font-medium text-[color:var(--color-accent)]'
      : 'tab-button border-b-2 border-transparent px-3 py-2 text-sm text-[color:var(--color-text)]/80 hover:text-[color:var(--color-text)]'
  }
}

function getSelectedPerson() {
  // Ambil data orang terpilih dari state daftar
  return (
    dashboardState.personBorrowRows.find(
      (personBorrow) => personBorrow.personId === dashboardState.selectedPersonId,
    ) || null
  )
}

function getSelectedTool() {
  // Ambil data alat terpilih dari state daftar
  return (
    dashboardState.toolStatusRows.find(
      (toolStatus) => toolStatus.toolId === dashboardState.selectedToolId,
    ) || null
  )
}

function renderCurrentLists() {
  // Render ulang list aktif dan panel detail
  const listSection = document.querySelector('#list-section')
  const detailSection = document.querySelector('#detail-section')

  if (dashboardState.activeTab === TAB_PERSON) {
    renderPersonTab(listSection, dashboardState.personBorrowRows, onPersonRowSelected)
  } else {
    renderToolTab(listSection, dashboardState.toolStatusRows, onToolRowSelected)
  }

  renderDetailPanel(detailSection, {
    activeTab: dashboardState.activeTab,
    selectedPerson: getSelectedPerson(),
    selectedTool: getSelectedTool(),
    onCloseDetail,
    onMarkToolReturned,
  })
}

function renderLoadError() {
  // Tampilkan atau sembunyikan pesan gagal muat data MySQL
  const loadErrorElement = document.querySelector('#load-error')
  if (!loadErrorElement) {
    return
  }
  if (!dashboardState.loadErrorMessage) {
    loadErrorElement.classList.add('hidden')
    loadErrorElement.textContent = ''
    return
  }
  loadErrorElement.classList.remove('hidden')
  loadErrorElement.textContent = dashboardState.loadErrorMessage
}

async function refreshDashboardData() {
  // Muat ulang ringkasan dan daftar dari API MySQL
  try {
    dashboardState.dashboardSummary = await fetchDashboardSummary()
    dashboardState.personBorrowRows = await fetchPersonBorrowList(
      dashboardState.statusFilter,
      dashboardState.searchQuery,
    )
    dashboardState.toolStatusRows = await fetchToolStatusList(
      dashboardState.statusFilter,
      dashboardState.searchQuery,
    )
    dashboardState.loadErrorMessage = ''
  } catch (error) {
    dashboardState.dashboardSummary = {
      borrowedCount: 0,
      overdueCount: 0,
      returnedTodayCount: 0,
      unknownFaceCount: 0,
    }
    dashboardState.personBorrowRows = []
    dashboardState.toolStatusRows = []
    dashboardState.loadErrorMessage = LABEL_LOAD_ERROR
    console.error(error)
  }

  renderLoadError()
  renderSummary(document.querySelector('#summary-section'), dashboardState.dashboardSummary)
  renderCurrentLists()
}

function onPersonRowSelected(personId) {
  // Simpan orang terpilih lalu tampilkan detailnya
  dashboardState.selectedPersonId = personId
  dashboardState.selectedToolId = null
  renderCurrentLists()
}

function onToolRowSelected(toolId) {
  // Simpan alat terpilih lalu tampilkan detailnya
  dashboardState.selectedToolId = toolId
  dashboardState.selectedPersonId = null
  renderCurrentLists()
}

function onCloseDetail() {
  // Tutup panel detail dan bersihkan pilihan
  dashboardState.selectedPersonId = null
  dashboardState.selectedToolId = null
  renderCurrentLists()
}

async function onMarkToolReturned(toolId) {
  // Tandai alat dikembalikan lalu muat ulang data dashboard
  await markToolReturned(toolId)
  dashboardState.selectedToolId = toolId
  await refreshDashboardData()
}

function onSearchQueryChanged(searchQuery) {
  // Perbarui kata kunci pencarian lalu muat ulang daftar
  dashboardState.searchQuery = searchQuery
  refreshDashboardData()
}

function onStatusFilterChanged(statusFilter) {
  // Perbarui filter status lalu muat ulang daftar
  dashboardState.statusFilter = statusFilter
  refreshDashboardData()
}

function onTabButtonClicked(tabName) {
  // Ganti tab aktif dan bersihkan detail yang tidak relevan
  dashboardState.activeTab = tabName
  if (tabName === TAB_PERSON) {
    dashboardState.selectedToolId = null
  } else {
    dashboardState.selectedPersonId = null
  }
  updateTabButtonStyles()
  renderCurrentLists()
}

export async function startDashboard(rootElement) {
  // Inisialisasi dashboard admin dan muat data awal
  createDashboardShell(rootElement)
  updateTabButtonStyles()

  const tabButtons = document.querySelectorAll('.tab-button')
  for (const tabButton of tabButtons) {
    tabButton.addEventListener('click', () => onTabButtonClicked(tabButton.dataset.tab))
  }

  bindSearchAndFilter({
    searchInputElement: document.querySelector('#search-input'),
    statusFilterElement: document.querySelector('#status-filter'),
    onSearchQueryChanged,
    onStatusFilterChanged,
  })

  await refreshDashboardData()
  window.setInterval(() => {
    refreshDashboardData()
  }, DASHBOARD_REFRESH_MS)
}
