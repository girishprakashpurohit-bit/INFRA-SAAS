/**
 * AnalyzeForm.jsx — "Ask the Agent" panel
 * Member 3 — Feature A, Step A5 + A6 (frontend side)
 * Learning: fetch POST, loading states, rendering ranked recommendation cards
 */
import { useState } from 'react'

function StackCard({ option }) {
  const borderColor = option.rank === 1 ? '#34d399' : option.rank === 2 ? '#60a5fa' : '#475569'
  return (
    <div style={{
      background: '#0f172a', borderRadius: 10, padding: 16,
      borderLeft: `3px solid ${borderColor}`, marginBottom: 12,
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span style={{ fontWeight: 700, color: '#f1f5f9', fontSize: 15 }}>
          #{option.rank} {option.name}
        </span>
        <span style={{ fontWeight: 700, color: '#34d399', fontSize: 14 }}>
          ${option.monthly_cost_usd.toFixed(2)}/mo
        </span>
      </div>

      <div style={{ fontSize: 11, color: '#64748b', margin: '6px 0' }}>
        {option.components.join('  ·  ')}
      </div>

      <div style={{ display: 'flex', gap: 16, marginTop: 8 }}>
        <div style={{ flex: 1 }}>
          <p style={{ fontSize: 11, color: '#34d399', fontWeight: 600, marginBottom: 4 }}>PROS</p>
          {option.pros.map(p => <p key={p} style={{ fontSize: 12, color: '#86efac' }}>+ {p}</p>)}
        </div>
        <div style={{ flex: 1 }}>
          <p style={{ fontSize: 11, color: '#f87171', fontWeight: 600, marginBottom: 4 }}>CONS</p>
          {option.cons.map(c => <p key={c} style={{ fontSize: 12, color: '#fca5a5' }}>− {c}</p>)}
        </div>
      </div>
      <p style={{ fontSize: 11, color: '#94a3b8', marginTop: 8 }}>Best for: {option.best_for}</p>
    </div>
  )
}

const EXAMPLES = [
  "RAG pipeline for 10,000 daily users with sub-2s latency",
  "LLM inference server with GPU, 500 users/day",
  "Simple REST API, 1000 daily users, low budget",
]

export default function AnalyzeForm() {
  const [description, setDescription] = useState('')
  const [budget, setBudget] = useState(500)
  const [region, setRegion] = useState('us-east-1')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const submit = async () => {
    if (!description.trim()) return
    setLoading(true); setError(''); setResult(null)
    try {
      const resp = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ description, monthly_budget_usd: Number(budget), region }),
      })
      if (!resp.ok) throw new Error(await resp.text())
      setResult(await resp.json())
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ maxWidth: 720 }}>
      <div style={{ background: '#1e293b', borderRadius: 12, padding: 24, marginBottom: 20 }}>
        <h2 style={{ fontSize: 16, fontWeight: 700, color: '#f1f5f9', marginBottom: 16 }}>
          Describe your project
        </h2>

        {/* Example chips */}
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 12 }}>
          {EXAMPLES.map(ex => (
            <button key={ex} onClick={() => setDescription(ex)} style={{
              fontSize: 11, background: '#0f172a', color: '#60a5fa', border: '1px solid #1e3a5f',
              borderRadius: 999, padding: '4px 10px', cursor: 'pointer',
            }}>
              {ex}
            </button>
          ))}
        </div>

        <textarea
          value={description}
          onChange={e => setDescription(e.target.value)}
          placeholder="e.g. We're building a RAG pipeline for 10,000 daily users with sub-2s latency…"
          rows={4}
          style={{
            width: '100%', padding: 12, background: '#0f172a', border: '1px solid #334155',
            borderRadius: 8, color: '#e2e8f0', fontSize: 14, resize: 'vertical',
          }}
        />

        <div style={{ display: 'flex', gap: 12, marginTop: 12, alignItems: 'center' }}>
          <label style={{ fontSize: 13, color: '#94a3b8' }}>
            Region
            <select value={region} onChange={e => setRegion(e.target.value)}
              style={{ marginLeft: 8, padding: '4px 8px', background: '#0f172a',
                border: '1px solid #334155', borderRadius: 6, color: '#e2e8f0', fontSize: 13 }}>
              <option value="us-east-1">us-east-1</option>
              <option value="us-west-2">us-west-2</option>
              <option value="eu-west-1">eu-west-1</option>
              <option value="ap-southeast-1">ap-southeast-1</option>
            </select>
          </label>
          <label style={{ fontSize: 13, color: '#94a3b8' }}>
            Monthly budget $
            <input type="number" value={budget} onChange={e => setBudget(e.target.value)}
              style={{ marginLeft: 8, width: 80, padding: '4px 8px', background: '#0f172a',
                border: '1px solid #334155', borderRadius: 6, color: '#e2e8f0', fontSize: 13 }} />
          </label>
          <button onClick={submit} disabled={loading} style={{
            marginLeft: 'auto', padding: '8px 24px', background: loading ? '#334155' : '#3b82f6',
            color: '#fff', border: 'none', borderRadius: 8, fontWeight: 600, cursor: loading ? 'default' : 'pointer',
          }}>
            {loading ? 'Analysing…' : 'Analyze →'}
          </button>
        </div>
        {error && <p style={{ color: '#f87171', fontSize: 12, marginTop: 8 }}>Error: {error}</p>}
      </div>

      {result && (
        <div>
          <div style={{ background: '#1e293b', borderRadius: 12, padding: 16, marginBottom: 16 }}>
            <p style={{ fontSize: 12, color: '#64748b', marginBottom: 6 }}>Parsed constraints</p>
            <pre style={{ fontSize: 11, color: '#94a3b8', whiteSpace: 'pre-wrap' }}>
              {JSON.stringify(result.parsed_requirements, null, 2)}
            </pre>
          </div>
          <p style={{ fontSize: 12, color: '#64748b', marginBottom: 12 }}>
            {result.options.length} options ranked (recommended: <strong style={{ color: '#34d399' }}>{result.recommended}</strong>)
          </p>
          {result.options.map(opt => <StackCard key={opt.rank} option={opt} />)}
        </div>
      )}
    </div>
  )
}
