
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Search, SlidersHorizontal, FileText, ArrowUpRight } from 'lucide-react'
import Sidebar from '../components/Sidebar'
import '../styles/Discovery.css'

const papers = [
  {
    title: 'Machine Learning Applications in Healthcare',
    authors: 'Research Team · 2025',
    category: 'Machine Learning',
    description: 'Exploring how machine learning models can support healthcare research and prediction.',
  },
  {
    title: 'Deep Learning for Climate Prediction',
    authors: 'Climate Research Group · 2024',
    category: 'Deep Learning',
    description: 'A study of deep learning approaches for understanding and predicting climate patterns.',
  },
  {
    title: 'Natural Language Processing in Scientific Research',
    authors: 'AI Research Lab · 2025',
    category: 'Artificial Intelligence',
    description: 'Investigating NLP techniques for analysing scientific publications and research data.',
  },
  {
    title: 'Data-Driven Approaches to Renewable Energy',
    authors: 'Energy Systems Lab · 2024',
    category: 'Data Science',
    description: 'Using data analysis methods to improve renewable energy research.',
  },
]

export default function Discovery() {
  const navigate = useNavigate()

  const [searchTerm, setSearchTerm] = useState('')
  const [activeCategory, setActiveCategory] = useState('All')
  const [sortOrder, setSortOrder] = useState('recent')

  const categories = [
    'All',
    'Machine Learning',
    'Deep Learning',
    'Artificial Intelligence',
    'Data Science',
  ]

  const filteredPapers = papers.filter((paper) => {
    const matchesSearch =
      paper.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
      paper.authors.toLowerCase().includes(searchTerm.toLowerCase()) ||
      paper.description.toLowerCase().includes(searchTerm.toLowerCase())

    const matchesCategory =
      activeCategory === 'All' || paper.category === activeCategory

    return matchesSearch && matchesCategory
  })

  const displayedPapers = [...filteredPapers].sort((a, b) => {
    if (sortOrder === 'title') {
      return a.title.localeCompare(b.title)
    }
    return 0
  })

  const openPaper = (paper) => {
    navigate('/paper-details', { state: { paper } })
  }

  return (
    <div className="dashboard-layout">
      <Sidebar />

      <main className="dashboard-main discovery-page">
        <header className="discovery-header">
          <span className="discovery-eyebrow">RESEARCH EXPLORER</span>
          <h1>Research Discovery</h1>
          <p>Find research papers, explore new ideas, and expand your knowledge.</p>
        </header>

        <section className="discovery-content">
          <div className="discovery-search-section">
            <div className="discovery-search">
              <Search size={20} />
              <input
                type="text"
                placeholder="Search papers, authors, or keywords..."
                value={searchTerm}
                onChange={(event) => setSearchTerm(event.target.value)}
              />
              <button type="button" aria-label="Search papers">
                <SlidersHorizontal size={19} />
              </button>
            </div>
          </div>

          <div className="discovery-filter-heading">
            <h2>Explore by topic</h2>
            <span>{filteredPapers.length} papers found</span>
          </div>

          <div className="discovery-categories">
            {categories.map((category) => (
              <button
                key={category}
                type="button"
                className={activeCategory === category ? 'selected' : ''}
                onClick={() => setActiveCategory(category)}
              >
                {category}
              </button>
            ))}
          </div>

          <div className="discovery-results-heading">
            <h2>Research Papers</h2>
            <button
              type="button"
              className={sortOrder === 'recent' ? 'selected' : ''}
              onClick={() => setSortOrder('recent')}
            >
              Recently Added
            </button>
            <button
              type="button"
              className={sortOrder === 'title' ? 'selected' : ''}
              onClick={() => setSortOrder('title')}
            >
              Sort by Title
            </button>
          </div>

          <div className="discovery-paper-list">
            {displayedPapers.length > 0 ? (
              displayedPapers.map((paper) => (
                <article
                  className="discovery-paper-card"
                  key={paper.title}
                  onClick={() => openPaper(paper)}
                  role="link"
                  tabIndex={0}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') {
                      openPaper(paper)
                    }
                  }}
                >
                  <div className="discovery-paper-icon">
                    <FileText size={22} />
                  </div>

                  <div className="discovery-paper-info">
                    <button
                      type="button"
                      className="discovery-paper-category"
                      onClick={(event) => {
                        event.stopPropagation()
                        setActiveCategory(paper.category)
                      }}
                    >
                      {paper.category}
                    </button>

                    <h3>{paper.title}</h3>
                    <p className="discovery-authors">{paper.authors}</p>
                    <p className="discovery-description">
                      {paper.description}
                    </p>
                  </div>

                  <button
                    className="discovery-paper-action"
                    type="button"
                    aria-label={`Open ${paper.title}`}
                    onClick={(event) => {
                      event.stopPropagation()
                      openPaper(paper)
                    }}
                  >
                    <ArrowUpRight size={20} />
                  </button>
                </article>
              ))
            ) : (
              <div className="discovery-empty">
                <Search size={28} />
                <h3>No papers found</h3>
                <p>Try another keyword or choose a different topic.</p>
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  )
}
