export function bindSearchAndFilter({
  searchInputElement,
  statusFilterElement,
  onSearchQueryChanged,
  onStatusFilterChanged,
}) {
  // Hubungkan input cari dan filter status ke controller
  searchInputElement.addEventListener('input', (inputEvent) => {
    onSearchQueryChanged(inputEvent.target.value.trim())
  })

  statusFilterElement.addEventListener('change', (changeEvent) => {
    onStatusFilterChanged(changeEvent.target.value)
  })
}
