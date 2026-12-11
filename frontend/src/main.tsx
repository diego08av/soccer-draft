import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import './style.css'
import './tournament.css'
import './admin.css'
import './pitch.css'

createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>)
