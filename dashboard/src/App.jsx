/**
 * App.jsx — Root layout
 * Member 3 — Feature B+C wired together
 * Three panels: System Health | Token Budget | Recommendations + Analyze
 */
import { useState } from 'react'
import SystemHealth from './components/SystemHealth.jsx'
import TokenBudget from './components/TokenBudget.jsx'
import Recommendations from './components/Recommendations.jsx'
import AnalyzeForm from './components/AnalyzeForm.jsx'

const TAB_STYLE = (active) => ({
  padding: '8px 20px',
  cursor: 'pointer',
  borderBottom: active ? '2px solid #60a5fa' : '2px solid transparent',
  color: active ? '#60a5fa' : '#94a3b8',
  background: 'none',
  border: 'none',
  fontSize: 14,
  fontWeight: active ? 600 : 400,
})

export default function App() {
  const [tab, setTab] = useState('monitor')

  return (
    <div style={{ minHeight: '100vh', padding: 24 }}>
      {/* Header */}
      <div style={{ marginBottom: 24 }}>
        <h1 style={{ fontSize: 22, fontWeight: 700, color: '#f1f5f9' }}>
          Infra Agent SaaS
        </h1>
        <p style={{ color: '#64748b', fontSize: 13, marginTop: 4 }}>
          AI-powered infrastructure design & real-time monitoring
        </p>
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: 4, borderBottom: '1px solid #1e293b', marginBottom: 24 }}>
        <button style={TAB_STYLE(tab === 'monitor')} onClick={() => setTab('monitor')}>
          Live Monitor
        </button>
        <button style={TAB_STYLE(tab === 'analyze')} onClick={() => setTab('analyze')}>
          Analyze Requirements
        </button>
      </div>

      {tab === 'monitor' && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
          {/* Full-width system health */}
          <div style={{ gridColumn: '1 / -1' }}>
            <SystemHealth />
          </div>
          <TokenBudget />
          <Recommendations />
        </div>
      )}

      {tab === 'analyze' && <AnalyzeForm />}
    </div>
  )
}
