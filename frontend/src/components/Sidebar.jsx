
import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard,
  FileText,
  Database,
  Users,
  ChartNoAxesCombined,
  Settings,
  LogIn,
} from 'lucide-react'

import '../styles/Sidebar.css'

const navigationItems = [
  { label: 'Dashboard', icon: LayoutDashboard },
  { label: 'Papers', icon: FileText },
  { label: 'Data Hub', icon: Database },
  { label: 'Collaboration', icon: Users },
  { label: 'Analytics', icon: ChartNoAxesCombined },
  { label: 'Settings', icon: Settings },
  { label: 'Login', icon: LogIn },
]

export default function Sidebar() {
  const [collapsed, setCollapsed] = useState(false)
  const navigate = useNavigate()
  const location = useLocation()

  const activeItem = {
    '/dashboard': 'Dashboard',
    '/discovery': 'Papers',
    '/datahub': 'Data Hub',
    '/collaboration': 'Collaboration',
    '/analytics': 'Analytics',
    '/settings': 'Settings',
    '/login': 'Login',
  }[location.pathname] || ''

  const handleNavigation = (label) => {
    const routes = {
      Dashboard: '/dashboard',
      Papers: '/discovery',
      'Data Hub': '/datahub',
      Collaboration: '/collaboration',
      Analytics: '/analytics',
      Settings: '/settings',
      Login: '/login',
    }

    if (routes[label]) {
      navigate(routes[label])
    }
  }

  return (
    <aside className={`sidebar ${collapsed ? 'collapsed' : ''}`}>
      <div className="sidebar-brand">
        <div className="sidebar-brand-text">
          <h2 className="brand-title">Research Hub</h2>
          <p className="brand-subtitle">Academic Platform</p>
        </div>

        <button
          className="sidebar-collapse"
          onClick={() => setCollapsed((previous) => !previous)}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          <span className="collapse-arrow">
            {collapsed ? '›' : '‹'}
          </span>
        </button>
      </div>

      <nav className="sidebar-navigation">
        {navigationItems.map(({ label, icon: Icon }) => (
          <button
            key={label}
            className={`sidebar-link ${activeItem === label ? 'active' : ''}`}
            onClick={() => handleNavigation(label)}
            title={collapsed ? label : ''}
          >
            <Icon size={19} />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      <div className="sidebar-profile">
        <div className="profile-avatar">DR</div>
        <div className="profile-info">
          <strong>Dr. Researcher</strong>
          <span>Research Account</span>
        </div>
      </div>
    </aside>
  )
}
