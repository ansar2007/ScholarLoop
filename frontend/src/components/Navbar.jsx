
import { useState } from 'react'
import { Link } from 'react-router-dom'
import '../styles/Navbar.css'

export default function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false)

  const closeMenu = () => {
    setMenuOpen(false)
  }

  return (
    <header className="navbar">
      <div className="navbar-container">

        {/* Logo */}
        <Link to="/" className="navbar-logo" onClick={closeMenu}>
          <span className="logo-icon">S</span>
          <span>ScholarLoop</span>
        </Link>

        {/* Navigation links */}
        <nav className={`navbar-links ${menuOpen ? 'active' : ''}`}>
          <Link to="/" onClick={closeMenu}>
            Home
          </Link>

          <Link to="/discovery" onClick={closeMenu}>
            Discover
          </Link>

          <Link to="/library" onClick={closeMenu}>
            Library
          </Link>

          <Link
            to="/dashboard"
            className="navbar-cta"
            onClick={closeMenu}
          >
            Get Started
          </Link>
        </nav>

        {/* Mobile menu button */}
        <button
          className="menu-toggle"
          onClick={() => setMenuOpen(!menuOpen)}
          aria-label="Toggle navigation menu"
          aria-expanded={menuOpen}
        >
          <span></span>
          <span></span>
          <span></span>
        </button>

      </div>
    </header>
  )
}
