
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Search,
  Plus,
  Bell,
  FileText,
  Users,
  Quote,
  Clock,
  ArrowUpRight,
  BookOpen,
  BrainCircuit,
  UserCircle,
  X,
} from 'lucide-react'

import Sidebar from '../components/Sidebar'
import '../styles/Dashboard.css'

const statistics = [
  {
    label: 'Total Papers',
    value: '24',
    growth: '+3 this week',
    icon: FileText,
    color: 'purple',
  },
  {
    label: 'Collaborators',
    value: '12',
    growth: '+2 new',
    icon: Users,
    color: 'blue',
  },
  {
    label: 'Citations',
    value: '156',
    growth: '+12 this month',
    icon: Quote,
    color: 'orange',
  },
  {
    label: 'In Progress',
    value: '8',
    growth: '3 due soon',
    icon: Clock,
    color: 'green',
  },
]

const initialPapers = [
  {
    title: 'Machine Learning Applications in Climate Research',
    status: 'Under Review',
  },
  {
    title: 'Quantum Computing Algorithms for Optimization',
    status: 'Published',
  },
  {
    title: 'Sustainable Energy Systems Analysis',
    status: 'In Draft',
  },
]

export default function Dashboard() {
  const navigate = useNavigate()

  const [recentPapers, setRecentPapers] = useState(initialPapers)
  const [showPaperForm, setShowPaperForm] = useState(false)
  const [showNotifications, setShowNotifications] = useState(false)
  const [hasUnreadNotifications, setHasUnreadNotifications] = useState(false)
  const [notice, setNotice] = useState('')
  const [paperTitle, setPaperTitle] = useState('')
  const [paperStatus, setPaperStatus] = useState('In Draft')

  const openPaperForm = () => {
    setNotice('')
    setShowPaperForm(true)
    setShowNotifications(false)
  }

  const addPaper = (event) => {
    event.preventDefault()

    const newPaper = {
      title: paperTitle.trim(),
      status: paperStatus,
    }

    setRecentPapers((previous) => [newPaper, ...previous])
    setPaperTitle('')
    setPaperStatus('In Draft')
    setShowPaperForm(false)
    setNotice('Your paper has been added to Recent Papers.')
  }

  const handleAnalyze = () => {
    setNotice(
      'The AI Analysis page will be available after the Analysis module is integrated.'
    )
  }

  return (
    <div className="dashboard-layout">
      <Sidebar />

      <main className="dashboard-main">

        {/* TOP NAVIGATION */}
        <header className="dashboard-topbar">
          <div className="dashboard-search">
            <Search size={19} />
            <input
              type="search"
              placeholder="Search papers, authors, or keywords..."
              onKeyDown={(event) => {
                if (event.key === 'Enter') {
                  navigate('/discovery')
                }
              }}
            />
          </div>

          <div className="dashboard-top-actions">

            <button
              className="new-paper-button"
              onClick={openPaperForm}
            >
              <Plus size={19} />
              New Paper
            </button>

            {/* NOTIFICATION BUTTON */}
            <div className="dashboard-action-wrapper">
              <button
                className="notification-button"
                aria-label="Notifications"
                onClick={() => {
                  setShowNotifications(!showNotifications)
                  setShowPaperForm(false)
                  setHasUnreadNotifications(false)
                }}
              >
                <Bell size={29} strokeWidth={3} />

                {hasUnreadNotifications && (
                  <span className="notification-dot"></span>
                )}
              </button>
              {showNotifications && (
                <div className="dashboard-popover">
                  <div className="dashboard-popover-heading">
                    <h3>Notifications</h3>

                    <button
                      onClick={() => setShowNotifications(false)}
                      aria-label="Close notifications"
                    >
                      <X size={17} />
                    </button>
                  </div>

                  <p>You don't have any new notifications.</p>
                </div>
              )}
            </div>

            {/* PROFILE BUTTON */}
            <button
              className="top-profile"
              aria-label="Open profile settings"
              title="Profile Settings"
              onClick={() => navigate('/settings')}
            >
              <UserCircle size={35} strokeWidth={2.8} />
            </button>

          </div>
        </header>

        {/* DASHBOARD CONTENT */}
        <section className="dashboard-content">

          <div className="dashboard-welcome">
            <div>
              <h1>Welcome back, Dr. Researcher.</h1>
              <p>Here's what's happening with your research today.</p>
            </div>
          </div>

          {notice && (
            <div className="dashboard-notice">
              <span>{notice}</span>

              <button
                onClick={() => setNotice('')}
                aria-label="Dismiss message"
              >
                <X size={16} />
              </button>
            </div>
          )}

          {/* STATISTICS */}
          <section className="statistics-grid">
            {statistics.map(({ label, value, growth, icon: Icon, color }) => (
              <article className="stat-card" key={label}>

                <div className="stat-card-top">
                  <span>{label}</span>

                  <div className={`stat-icon ${color}`}>
                    <Icon size={23} strokeWidth={2.5} />
                  </div>
                </div>

                <h2>{value}</h2>

                <div className="stat-growth">
                  <ArrowUpRight size={16} strokeWidth={2.5} />
                  <span>{growth}</span>
                </div>

              </article>
            ))}
          </section>

          {/* MAIN PANELS */}
          <section className="dashboard-panels">

            <div className="recent-papers-panel">
              <div className="panel-heading">
                <h2>Recent Papers</h2>

                <button
                  className="view-all-button"
                  onClick={() => navigate('/discovery')}
                >
                  View all <ArrowUpRight size={15} />
                </button>
              </div>

              <div className="recent-papers-list">
                {recentPapers.map((paper, index) => (
                  <article
                    className="recent-paper"
                    key={`${paper.title}-${index}`}
                  >
                    <div className="paper-icon">
                      <FileText size={20} />
                    </div>

                    <div className="paper-information">
                      <h3>{paper.title}</h3>
                      <p>Research paper</p>
                    </div>

                    <span
                      className={`paper-status ${paper.status
                        .toLowerCase()
                        .replaceAll(' ', '-')}`}
                    >
                      {paper.status}
                    </span>

                    <ArrowUpRight size={17} />
                  </article>
                ))}
              </div>
            </div>

            <div className="dashboard-side-panels">

              <section className="upcoming-panel">
                <h2>Upcoming Deadlines</h2>
                <p>No upcoming deadlines available.</p>
              </section>

              <section className="quick-actions-panel">
                <h2>Quick Actions</h2>

                <button onClick={openPaperForm}>
                  <Plus size={19} />
                  Add New Paper
                </button>

                <button onClick={() => navigate('/discovery')}>
                  <BookOpen size={19} />
                  Explore Papers
                </button>

                <button onClick={handleAnalyze}>
                  <BrainCircuit size={19} />
                  Analyze Research
                </button>
              </section>

            </div>
          </section>
        </section>

        {/* ADD PAPER MODAL */}
        {showPaperForm && (
          <div
            className="dashboard-modal-overlay"
            onClick={() => setShowPaperForm(false)}
          >
            <div
              className="dashboard-modal"
              onClick={(event) => event.stopPropagation()}
            >
              <div className="dashboard-modal-heading">
                <div>
                  <span>RESEARCH WORKSPACE</span>
                  <h2>Add New Paper</h2>
                  <p>Add a paper to your research dashboard.</p>
                </div>

                <button
                  onClick={() => setShowPaperForm(false)}
                  aria-label="Close form"
                >
                  <X size={21} />
                </button>
              </div>

              <form onSubmit={addPaper}>
                <label htmlFor="paper-title">Paper Title</label>

                <input
                  id="paper-title"
                  type="text"
                  placeholder="Enter your research paper title"
                  value={paperTitle}
                  onChange={(event) => setPaperTitle(event.target.value)}
                  required
                />

                <label htmlFor="paper-status">Research Status</label>

                <select
                  id="paper-status"
                  value={paperStatus}
                  onChange={(event) => setPaperStatus(event.target.value)}
                >
                  <option value="In Draft">In Draft</option>
                  <option value="Under Review">Under Review</option>
                  <option value="Published">Published</option>
                </select>

                <div className="dashboard-modal-actions">
                  <button
                    type="button"
                    className="cancel-paper-button"
                    onClick={() => setShowPaperForm(false)}
                  >
                    Cancel
                  </button>

                  <button
                    type="submit"
                    className="save-paper-button"
                  >
                    <Plus size={17} />
                    Add Paper
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}

      </main>
    </div>
  )
}
