import { useAuth } from '../../../auth'

const KEY = 'ambifo.discovery.assessmentId'

export function useCanEditDiscovery(): boolean {
  const { user } = useAuth()
  return !!user?.is_admin
}

export function getSelectedAssessmentId(): number | null {
  const raw = localStorage.getItem(KEY)
  if (!raw) return null
  const id = Number(raw)
  return Number.isFinite(id) && id > 0 ? id : null
}

export function setSelectedAssessmentId(id: number | null) {
  if (id && id > 0) localStorage.setItem(KEY, String(id))
  else localStorage.removeItem(KEY)
}
