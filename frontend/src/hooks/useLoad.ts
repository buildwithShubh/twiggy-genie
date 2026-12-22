import { useCallback, useEffect, useState, type DependencyList } from 'react'

/** Load data with loading/error states; `reload` refetches, `set` replaces it. */
export function useLoad<T>(load: () => Promise<T>, deps: DependencyList) {
  const [data, set] = useState<T | null>(null)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)
  useEffect(() => {
    let live = true
    setError('')
    load().then(result => live && set(result)).catch(e => live && setError((e as Error).message))
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, version])
  return { data, set, error, setError, reload: useCallback(() => setVersion(v => v + 1), []) }
}
