import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import CompanyWorkspace from './CompanyWorkspace'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <CompanyWorkspace/>
  </StrictMode>,
)
