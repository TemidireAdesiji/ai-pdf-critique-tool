import { useEffect, useState } from 'react'
import { ChevronDown, CircleCheck, CircleAlert, Download } from 'lucide-react'

interface ReferenceCase {
  id: string
  name: string
  computed: number | null
  expected: number | null
  calculation: string
  matches: boolean
}

export function ReferenceChecks() {
  const [result, setResult] = useState<{ policy: string; checks: ReferenceCase[] } | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/evaluation', { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error()
        return response.json()
      })
      .then(setResult)
      .catch(() => {
        if (!controller.signal.aborted) setError(true)
      })
    return () => controller.abort()
  }, [])
  const matched = result?.checks.filter((c) => c.matches).length
  return (
    <section className="panel reference-checks" aria-labelledby="reference-title">
      <div className="reference-head">
        <div>
          <h2 id="reference-title">Verify the calculations</h2>
          <p>Compare the engine with hand-worked examples. Each case uses synthetic inputs.</p>
        </div>
        <a className="btn" href="/api/evaluation.zip" download>
          <Download size={15} />
          Evaluation kit
        </a>
      </div>
      {error && <p role="alert">Checks unavailable. Reload the page to try again.</p>}
      {result && (
        <>
          <div className="reference-summary" role="status">
            <strong>
              {matched} of {result.checks.length} match
            </strong>
            <span>{result.policy}</span>
          </div>
          <div className="reference-grid">
            {result.checks.map((c) => (
              <details key={c.id}>
                <summary>
                  {c.matches ? (
                    <CircleCheck size={17} color="#247259" aria-label="Match" role="img" />
                  ) : (
                    <CircleAlert size={17} color="#b73b2e" aria-label="Mismatch" role="img" />
                  )}
                  <span>{c.name}</span>
                  <b>{c.computed ?? 'Unscored'}</b>
                  <ChevronDown size={15} />
                </summary>
                <p>
                  <strong>
                    Site {c.id} · Expected {c.expected ?? 'unscored'}
                  </strong>
                  {c.calculation}
                </p>
              </details>
            ))}
          </div>
        </>
      )}
      <p>
        The kit includes equipment, weather, expected results, a GeoJSON layer and file checksums.
        These checks cover arithmetic and missing inputs. Field performance requires separate
        evaluation.
      </p>
    </section>
  )
}
