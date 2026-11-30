
import { useNavigate } from 'react-router-dom'
import '../styles/Landing.css'

const features = [
  {
    icon: '⌕',
    title: 'Discover Research',
    description: 'Find academic papers and explore new research topics.',
    path: '/discovery',
  },
  {
    icon: '✧',
    title: 'AI-Powered Analysis',
    description: 'Break down complex research into understandable insights.',
    path: '/analysis',
  },
  {
    icon: '▤',
    title: 'Personal Library',
    description: 'Save and organize the papers that matter to you.',
    path: '/library',
  },
]

const papers = [
  {
    tag: 'MACHINE LEARNING',
    title: 'The Future of Artificial Intelligence',
    author: 'Research preview · 2026',
    color: 'purple',
  },
  {
    tag: 'NEURAL NETWORKS',
    title: 'Understanding Deep Learning Models',
    author: 'Research preview · 2026',
    color: 'blue',
  },
  {
    tag: 'DATA SCIENCE',
    title: 'New Directions in Data Discovery',
    author: 'Research preview · 2026',
    color: 'pink',
  },
]

export default function Landing() {
  const navigate = useNavigate()

  return (
    <main className="landing-page" id="home">
      <section className="hero">
        <div className="hero-glow hero-glow-one" />
        <div className="hero-glow hero-glow-two" />
        <div className="hero-grid" />

        <div className="hero-content">
          <div className="hero-label">
            <span className="status-dot" />
            YOUR AI-POWERED RESEARCH COMPANION
          </div>

          <h1>
            Research smarter.
            <span> Discover deeper.</span>
          </h1>

          <p className="hero-description">
            Explore academic research, discover meaningful insights, and
            understand complex papers — all in one place.
          </p>

          <div className="hero-actions">
            <button
              className="hero-button"
              onClick={() => navigate('/discovery')}
            >
              Explore Research <span>→</span>
            </button>
            <a href="#features" className="hero-secondary">
              Discover ScholarLoop
            </a>
          </div>

          <div className="hero-note">
            <span>✦</span> Built to make research easier to explore
          </div>
        </div>

        <div className="floating-papers" aria-hidden="true">
          {papers.map((paper, index) => (
            <article
              className={`floating-paper paper-${index + 1} ${paper.color}`}
              key={paper.title}
            >
              <div className="paper-top">
                <span className="paper-icon">▤</span>
                <span className="paper-dots">•••</span>
              </div>
              <span className="paper-tag">{paper.tag}</span>
              <h3>{paper.title}</h3>
              <p>{paper.author}</p>
              <div className="paper-lines">
                <span />
                <span />
                <span />
              </div>
            </article>
          ))}

          <div className="orbit orbit-one" />
          <div className="orbit orbit-two" />
          <div className="orbit-core">S</div>
        </div>
      </section>

      <section className="features-section" id="features">
        <div className="section-heading">
          <span className="section-eyebrow">ONE PLATFORM, MANY POSSIBILITIES</span>
          <h2>Everything your research needs.</h2>
          <p>
            From finding the right paper to understanding its ideas,
            ScholarLoop brings your research workflow together.
          </p>
        </div>

        <div className="feature-grid">
          {features.map((feature) => (
            <article
              className="feature-card"
              key={feature.title}
              onClick={() => navigate(feature.path)}
              role="link"
              tabIndex={0}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault()
                  navigate(feature.path)
                }
              }}
            >
              <div className="feature-icon">{feature.icon}</div>
              <h3>{feature.title}</h3>
              <p>{feature.description}</p>
              <span className="feature-arrow">↗</span>
            </article>
          ))}
        </div>
      </section>
    </main>
  )
}

