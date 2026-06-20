/**
 * TokenBudget.jsx — Prompt vs completion donut, burn rate, budget gauge
 * Member 3 — Feature C, Step C5
 * Learning: PieChart, derived state, budget projection UI
 */
import { useEffect, useRef, useState } from 'react'
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from 'recharts'

const COLORS = ['#60a5fa', '#f59e0b']

function BudgetBar({ pct, risk }) {
  const color = risk ? '#ef4444' : pct > 70 ? '#f59e0b' : '#34d399'
  return (
    <div style={{ marginTop: 12 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, color: '#94a3b8', marginBottom: 4 }}>
        <span>Budget used</span>
        <span style={{ color }}>{pct.toFixed(1)}%</span>
      </div>
      <div style={{ height: 8, background: '#0f172a', borderRadius: 99 }}>
        <div style={{ height: '100%', width: `${Math.min(pct, 100)}%`, background: color, borderRadius: 99, transition: 'width 0.5s' }} />
      </div>
    </div>
  )
}

export default function TokenBudget() {
  const [summary, setSummary] = useState(null)
  const esRef = useRef(null)

  // Fetch summary once, then update via SSE snapshots
  useEffect(() => {
    fetch('/api/tokens/summary').then(r => r.json()).then(setSummary).catch(() => {})

    esRef.current = new EventSource('/api/tokens/stream')
    esRef.current.onmessage = (e) => {
      const msg = JSON.parse(e.data)
      if (msg.type === 'budget_snapshot') {
        setSummary(prev => prev ? { ...prev, ...msg } : msg)
      }
    }
    return () => esRef.current?.close()
  }, [])

  if (!summary) {
    return (
      <div style={{ background: '#1e293b', borderRadius: 12, padding: 20 }}>
        <p style={{ color: '#475569', fontSize: 13 }}>Waiting for token data…</p>
      </div>
    )
  }

  const prompt     = summary.totals?.prompt || 0
  const completion = summary.totals?.completion || 0
  const cost       = summary.totals?.cost || 0
  const requests   = summary.totals?.requests || 0
  const pieData    = [
    { name: 'Prompt tokens',     value: prompt },
    { name: 'Completion tokens', value: completion },
  ]

  return (
    <div style={{ background: '#1e293b', borderRadius: 12, padding: 20 }}>
      <h2 style={{ fontSize: 14, fontWeight: 600, color: '#94a3b8', marginBottom: 16 }}>Token Budget</h2>

      <div style={{ display: 'flex', gap: 20, alignItems: 'center' }}>
        <ResponsiveContainer width={120} height={120}>
          <PieChart>
            <Pie data={pieData} cx="50%" cy="50%" innerRadius={35} outerRadius={55} dataKey="value" strokeWidth={0}>
              {pieData.map((_, i) => <Cell key={i} fill={COLORS[i]} />)}
            </Pie>
            <Tooltip formatter={(v) => v.toLocaleString()} contentStyle={{ background: '#0f172a', border: 'none', fontSize: 11 }} />
          </PieChart>
        </ResponsiveContainer>

        <div style={{ flex: 1 }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
            {[
              { label: 'Prompt',      value: prompt.toLocaleString(),      color: '#60a5fa' },
              { label: 'Completion',  value: completion.toLocaleString(),  color: '#f59e0b' },
              { label: 'Total Cost',  value: `$${cost.toFixed(4)}`,        color: '#34d399' },
              { label: 'Requests',    value: requests.toLocaleString(),    color: '#f472b6' },
            ].map(s => (
              <div key={s.label}>
                <div style={{ fontSize: 10, color: '#64748b' }}>{s.label}</div>
                <div style={{ fontSize: 16, fontWeight: 700, color: s.color }}>{s.value}</div>
              </div>
            ))}
          </div>
          <BudgetBar pct={summary.budget_used_pct || 0} risk={summary.overrun_risk} />
          {summary.projected_exhaustion_hours && (
            <p style={{ fontSize: 11, color: '#f87171', marginTop: 6 }}>
              ⚠ Budget exhausted in ~{summary.projected_exhaustion_hours}h at current rate
            </p>
          )}
        </div>
      </div>
    </div>
  )
}
