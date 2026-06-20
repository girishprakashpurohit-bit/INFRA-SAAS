/**
 * Recommendations.jsx — Actionable cards from the recommendation engine
 * Member 3 — Feature C, Step C6 + C7
 * Learning: polling vs SSE, conditional rendering, card UI
 */
import { useEffect, useState } from 'react'

function RecommendationCard({ rec }) {
  return (
    <div style={{
      background: '#0f172a', borderRadius: 10, padding: 14,
      borderLeft: '3px solid #f59e0b', marginBottom: 10,
    }}>
      <p style={{ fontSize: 13, color: '#e2e8f0', lineHeight: 1.5 }}>{rec.message}</p>
      <p style={{ fontSize: 11, color: '#34d399', marginTop: 6 }}>💡 {rec.savings_hint}</p>
    </div>
  )
}

export default function Recommendations() {
  const [recs, setRecs] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const poll = () => {
      fetch('/api/tokens/recommendations')
        .then(r => r.json())
        .then(d => { setRecs(d.recommendations || []); setLoading(false) })
        .catch(() => setLoading(false))
    }
    poll()
    // Poll every 10 seconds — recommendations don't need real-time updates
    const interval = setInterval(poll, 10000)
    return () => clearInterval(interval)
  }, [])

  return (
    <div style={{ background: '#1e293b', borderRadius: 12, padding: 20 }}>
      <h2 style={{ fontSize: 14, fontWeight: 600, color: '#94a3b8', marginBottom: 16 }}>
        Optimization Recommendations
        {recs.length > 0 && (
          <span style={{ marginLeft: 8, background: '#f59e0b', color: '#0f172a', borderRadius: 999, padding: '1px 7px', fontSize: 11 }}>
            {recs.length}
          </span>
        )}
      </h2>

      {loading && <p style={{ color: '#475569', fontSize: 13 }}>Analysing…</p>}
      {!loading && recs.length === 0 && (
        <p style={{ color: '#34d399', fontSize: 13 }}>✓ No issues detected. System looks healthy.</p>
      )}
      {recs.map(r => <RecommendationCard key={r.id} rec={r} />)}
    </div>
  )
}
