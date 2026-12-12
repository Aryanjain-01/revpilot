import { useState } from 'react'

export const hosted = import.meta.env.VITE_HOSTED_DEMO === 'true'
export const workspaceName = hosted ? 'Public demo' : 'Local workspace'

// ISO calendar dates have no time-zone offset. April begins the next fiscal period.
export function financialYearStart(date: string) {
  return Number(date.slice(0, 4)) - (Number(date.slice(5, 7)) < 4 ? 1 : 0)
}

export function useWorkspaceFilters(latest?: string | null) {
  const [workspace, setWorkspace] = useState(workspaceName)
  const [chosenYear, setYear] = useState<number | null>(null)
  const [currentYear] = useState(() => financialYearStart(
    new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
  ))
  const year = chosenYear ?? (latest ? financialYearStart(latest) : currentYear)
  return { workspace, setWorkspace, year, setYear }
}

export type WorkspaceFilters = {
  workspace: string
  setWorkspace: (value: string) => void
  year: number
  setYear: (value: number) => void
  options?: { id: string; name: string }[]
}
