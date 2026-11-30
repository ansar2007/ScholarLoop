
import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { ArrowLeft, FileText, Bookmark } from 'lucide-react'
import Sidebar from '../components/Sidebar'
import { savePaper } from '../services/libraryService'

export default function PaperDetails() {
  const location = useLocation()
  const navigate = useNavigate()
  const paper = location.state?.paper

  const [saved, setSaved] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function handleSave() {
    try {
      setSaving(true)
      setError('')
      await savePaper({
        ...paper,
        abstract: paper.abstract || paper.description || ''
      })
      setSaved(true)
    } catch {
      setError('Unable to save this paper. Please try again.')
    } finally {
      setSaving(false)
    }
  }

  if (!paper) {
    return (
      <div className="dashboard-layout">
        <Sidebar />
        <main className="dashboard-main" style={{
          background: '#ffffff',
          color: '#1e293b',
          minHeight: '100vh',
          padding: '30px'
        }}>
          <button type="button" onClick={() => navigate('/discovery')}>
            <ArrowLeft size={18} /> Back to Discovery
          </button>
          <h1>Paper Details</h1>
          <p>No paper was selected. Please return to Discovery and select a paper.</p>
        </main>
      </div>
    )
  }

  const year = paper.authors?.match(/\d{4}/)?.[0] || 'Not specified'

  return (
    <div className="dashboard-layout">
      <Sidebar />

      <main className="dashboard-main" style={{
        background: '#ffffff',
        color: '#1e293b',
        minHeight: '100vh',
        padding: '30px'
      }}>
        <button
          type="button"
          onClick={() => navigate('/discovery')}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '8px',
            padding: '10px 16px',
            background: '#e2e8f0',
            color: '#0f172a',
            border: '1px solid #cbd5e1',
            borderRadius: '8px',
            cursor: 'pointer'
          }}
        >
          <ArrowLeft size={18} /> Back to Discovery
        </button>

        <section style={{
          maxWidth: '850px',
          margin: '40px auto',
          padding: '32px',
          background: '#ffffff',
          color: '#1e293b'
        }}>
          <span style={{ color: '#475569', fontWeight: '700' }}>
            PAPER DETAILS
          </span>

          <h1 style={{
            color: '#0f172a',
            marginTop: '15px',
            fontSize: '32px'
          }}>
            {paper.title}
          </h1>

          <p style={{
            color: '#334155',
            lineHeight: '1.8',
            marginTop: '15px'
          }}>
            {paper.description}
          </p>

          <div style={{
            marginTop: '25px',
            padding: '20px',
            background: '#f8fafc',
            border: '1px solid #e2e8f0',
            borderRadius: '10px',
            lineHeight: '2',
            color: '#334155'
          }}>
            <p><strong>Authors:</strong> {paper.authors}</p>
            <p><strong>Year:</strong> {year}</p>
            <p><strong>Category:</strong> {paper.category}</p>
          </div>

          <button
            type="button"
            onClick={handleSave}
            disabled={saving || saved}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '10px',
              width: '100%',
              marginTop: '25px',
              padding: '15px',
              background: saved ? '#dcfce7' : '#4f46e5',
              color: saved ? '#166534' : '#ffffff',
              border: 'none',
              borderRadius: '10px',
              cursor: saved || saving ? 'default' : 'pointer',
              fontWeight: '600'
            }}
          >
            <Bookmark size={19} />
            {saving ? 'Saving...' : saved ? 'Saved to Library' : 'Save to Library'}
          </button>

          {error && (
            <p style={{ color: '#dc2626', marginTop: '10px' }}>
              {error}
            </p>
          )}

          <button
            type="button"
            onClick={() => navigate('/research-info', { state: { paper } })}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '15px',
              width: '100%',
              marginTop: '20px',
              padding: '22px',
              background: '#f1f5f9',
              color: '#0f172a',
              border: '1px solid #cbd5e1',
              borderRadius: '12px',
              cursor: 'pointer',
              textAlign: 'left'
            }}
          >
            <FileText size={28} />
            <span>
              <strong style={{ display: 'block', fontSize: '17px' }}>
                About this research
              </strong>
              <span style={{ display: 'block', marginTop: '6px' }}>
                Click here to explore this research topic in detail.
              </span>
            </span>
          </button>
        </section>
      </main>
    </div>
  )
}
