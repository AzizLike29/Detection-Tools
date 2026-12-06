import './style.css'
import { startDashboard } from './app/dashboardController.js'

// Start the admin tool borrowing monitor page
const applicationRoot = document.querySelector('#app')
startDashboard(applicationRoot)
