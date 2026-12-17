import { Badge } from '../ui'

export default function StatusBadge({ status }: { status: string }) {
  const active = status.toLowerCase() === 'active'
  return <Badge tone={active ? 'green' : 'coral'}>{active ? 'Active' : 'Inactive'}</Badge>
}
