import { useEffect, useState } from 'react'
import { adminApi } from '../../services/api'
import type { AdminRestaurant, Page } from '../../types/admin'

/** Distinct cities that already have restaurants, for form suggestions. */
export function useAuthedCities(): string[] {
  const [cities, setCities] = useState<string[]>([])
  useEffect(() => {
    adminApi<Page<AdminRestaurant>>('/api/admin/restaurants?limit=200').then(p => setCities([...new Set(p.items.map(r => r.city))].sort())).catch(() => {})
  }, [])
  return cities
}
