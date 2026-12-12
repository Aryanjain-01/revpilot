import { Layers } from 'lucide-react'
import { workspaceName, type WorkspaceFilters } from './workspace'

export function WorkspacePicker({ workspace, setWorkspace, options = [{ id: workspaceName, name: workspaceName }] }: Pick<WorkspaceFilters, 'workspace' | 'setWorkspace'> & {options?: {id: string; name: string}[]}) {
  return <label className="workspace-picker" title={options.find(item => item.id === workspace)?.name}>
    <Layers size={17} aria-hidden="true"/>
    <select aria-label="Workspace" value={workspace} onChange={e => setWorkspace(e.target.value)}>
      {options.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
    </select>
  </label>
}
