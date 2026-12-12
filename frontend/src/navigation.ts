import {
  Bell, BookOpen, Boxes, Building2, ChartColumn, ChartNoAxesCombined, CircleHelp,
  FileInput, FileOutput, House, Landmark, Plug, Receipt, Settings, ShoppingBag,
  ShoppingCart, Sparkles, TrendingUp, Users,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

export const sectionOrder = ['overview', 'performance', 'investigation'] as const
export const masterEntries = {
  customers: 'Customers', suppliers: 'Suppliers', products: 'Inventory', accounts: 'Accounting',
} as const
export type MasterSection = keyof typeof masterEntries
export type SectionId = typeof sectionOrder[number] | MasterSection
export function isMasterSection(id: string): id is MasterSection {
  return Object.hasOwn(masterEntries, id)
}
type Entry = { label: string; Icon: LucideIcon } & (
  | { kind: 'section'; id: SectionId }
  | { kind: 'guide' | 'planned' }
)

export const navigation: { label: string; entries: Entry[] }[] = [
  { label: 'Workspace', entries: [
    { label: 'Home', Icon: House, kind: 'section', id: 'overview' },
    { label: 'AI Assistant', Icon: Sparkles, kind: 'section', id: 'investigation' },
    { label: 'Notifications', Icon: Bell, kind: 'planned' },
  ] },
  { label: 'Business', entries: [
    { label: 'Sales', Icon: ShoppingBag, kind: 'planned' },
    { label: 'Purchases', Icon: ShoppingCart, kind: 'planned' },
    { label: 'Inventory', Icon: Boxes, kind: 'planned' },
    { label: 'Customers', Icon: Users, kind: 'planned' },
    { label: 'Suppliers', Icon: Building2, kind: 'planned' },
  ] },
  { label: 'Finance', entries: [
    { label: 'Accounting', Icon: BookOpen, kind: 'planned' },
    { label: 'Banking', Icon: Landmark, kind: 'planned' },
    { label: 'Receivables', Icon: FileInput, kind: 'planned' },
    { label: 'Payables', Icon: FileOutput, kind: 'planned' },
    { label: 'Expenses', Icon: Receipt, kind: 'planned' },
  ] },
  { label: 'Intelligence', entries: [
    { label: 'Reports', Icon: ChartColumn, kind: 'planned' },
    { label: 'Analytics', Icon: ChartNoAxesCombined, kind: 'section', id: 'performance' },
    { label: 'Forecasting', Icon: TrendingUp, kind: 'planned' },
  ] },
  { label: 'Administration', entries: [
    { label: 'Integrations', Icon: Plug, kind: 'planned' },
    { label: 'Settings', Icon: Settings, kind: 'planned' },
    { label: 'Help & Support', Icon: CircleHelp, kind: 'guide' },
  ] },
]

export function workspaceNavigation(company: boolean) {
  if (!company) return navigation
  return navigation.map(group => ({ ...group, entries: group.entries.map((entry): Entry => {
    const match = Object.entries(masterEntries).find(([,label]) => label === entry.label)
    return match ? { ...entry, kind: 'section', id: match[0] as MasterSection } : entry
  }) }))
}

export function sectionLabel(id: SectionId) {
  if (isMasterSection(id)) return masterEntries[id]
  return navigation.flatMap(group => group.entries).find(entry => entry.kind === 'section' && entry.id === id)?.label
}
