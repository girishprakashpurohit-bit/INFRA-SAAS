/**
 * SystemHealth.jsx — Live CPU / Memory / GPU / Latency / Errors charts
 * Member 3 — Feature B, Steps B5 + B6
 * Learning: SSE consumer, Recharts LineChart, React state with rolling window
 */
import { useEffect, useRef, useState } from 'react'
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend } from 'recharts'

const MAX_POINTS = 60   // keep 60 seconds of history on chart

const METRICS = [
  { key: 'cpu_pct',    label: 'CPU %',      color: '#60a5fa' },
  { key: 'mem_pct',    label: 'Memory %',   color: '#34d399' },
  { key: 'gpu_pct',    label: 'GPU %',      color: '#f59e0b' },
  { key: 'latency_ms', label: 'Latency ms', color: '#f472b6' },
  { key: 'error_rate', label: 'Errors/s',   color: '#f87171' },
]

function Card({ children, title }) {
  return (
    <div style={{ background: '#1e293b', borderRadius: 12, padding: 20 }}>
      <h2 style={{ fontSize: 14, fontWeight: 600, color: '#94a3b8', marginBottom: 16 }}>{title}</h2>
      {children}
    </div>
  )
}

function StatusBadge({ value, metric }) {
  const thresholds = { cpu_pct: 80, mem_pct: 85, gpu_pct: 90, latency_ms: 1500, error_rate: 2 }
  const warn = value > (thresholds[metric] || 90)
  return (
    <span style={{
      display: 'inline-block', padding: '2px 8px', borderRadius: 999,
      fontSize: 11, fontWeight: 700,
      background: warn ? '#7f1d1d' : '#14532d',
      color: warn ? '#fca5a5' : '#86efac',
    }}>
      {warn ? '⚠ HIGH' : '✓ OK'}
    </span>
  )
}

export default function SystemHealth() {
  const [data, setData] = useState([])
  const [latest, setLatest] = useState({})
  const esRef = useRef(null)

  useEffect(() => {
    // Learning B6: connect to SSE stream — one persistent connection, events arrive every second
    esRef.current = new EventSource('/api/metrics/stream')
    esRef.current.onmessage = (e) => {
      const snapshot = JSON.parse(e.data)
      setLatest(snapshot)
      setData((prev) => {
        const next = [...prev, { ...snapshot, time: new Date(snapshot.ts * 1000).toLocaleTimeString() }]
        return next.slice(-MAX_POINTS)   // rolling window
      })
    }
    return () => esRef.current?.close()
  }, [])

  return (
    <Card title="System Health — Live">
      {/* Stat badges */}
      <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', marginBottom: 20 }}>
        {METRICS.map(m => (
          <div key={m.key} style={{ minWidth: 110 }}>
            <div style={{ fontSize: 11, color: '#64748b', marginBottom: 2 }}>{m.label}</div>
            <div style={{ fontSize: 20, fontWeight: 700, color: m.color }}>
              {latest[m.key] !== undefined ? latest[m.key].toFixed(1) : '—'}
            </div>
            {latest[m.key] !== undefined && <StatusBadge value={latest[m.key]} metric={m.key} />}
          </div>
        ))}
      </div>

      {/* Chart */}
      <ResponsiveContainer width="100%" height={220}>
        <LineChart data={data} margin={{ top: 0, right: 10, left: -20, bottom: 0 }}>
          <XAxis dataKey="time" tick={{ fontSize: 10, fill: '#475569' }} interval={9} />
          <YAxis tick={{ fontSize: 10, fill: '#475569' }} />
          <Tooltip
            contentStyle={{ background: '#0f172a', border: '1px solid #334155', borderRadius: 8 }}
            labelStyle={{ color: '#94a3b8' }}
          />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          {METRICS.filter(m => m.key !== 'error_rate').map(m => (
            <Line key={m.key} type="monotone" dataKey={m.key} name={m.label}
              stroke={m.color} dot={false} strokeWidth={2} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </Card>
  )
}
