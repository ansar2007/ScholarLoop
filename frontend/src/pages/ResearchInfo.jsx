
import { useLocation, useNavigate } from 'react-router-dom'
import { ArrowLeft, BookOpen, Lightbulb, Settings, Target } from 'lucide-react'
import Sidebar from '../components/Sidebar'

const researchContent = {
  'Machine Learning': {
    introduction: 'Machine Learning in healthcare uses computer algorithms to learn patterns from medical data and help healthcare professionals make better decisions.',
    howItWorks: 'Machine learning systems are trained using medical records, laboratory reports, medical images and patient information. They learn patterns from this data and use those patterns to make predictions about new cases.',
    methods: [
      'Supervised Learning: Learning from labelled medical data.',
      'Unsupervised Learning: Discovering hidden patterns in patient data.',
      'Deep Learning: Using neural networks to analyse complex medical information.'
    ],
    applications: [
      'Early detection of diseases such as cancer.',
      'Predicting patient health risks.',
      'Analysing medical images such as X-rays and MRI scans.',
      'Supporting personalised treatment planning.'
    ],
    benefits: [
      'Can help identify health risks earlier.',
      'Can process large amounts of medical data.',
      'Can support doctors in making informed decisions.'
    ],
    challenges: [
      'Patient data privacy and security.',
      'Biased or incomplete training data.',
      'The need for medical expert supervision.'
    ]
  },

  'Deep Learning': {
    introduction: 'Deep Learning for climate prediction uses multi-layered neural networks to study complex climate data and identify patterns that can help predict future weather and climate conditions.',
    howItWorks: 'Deep learning models are trained using historical temperature records, rainfall measurements, satellite images, ocean observations and atmospheric data. They learn relationships between these factors and use them to estimate future climate patterns.',
    methods: [
      'Convolutional Neural Networks (CNNs): Useful for analysing satellite and climate images.',
      'Recurrent Neural Networks (RNNs): Useful for studying time-based climate data.',
      'Long Short-Term Memory (LSTM): Helps analyse long-term climate patterns.'
    ],
    applications: [
      'Temperature and rainfall prediction.',
      'Monitoring droughts and floods.',
      'Studying changing weather patterns.',
      'Supporting climate change research.'
    ],
    benefits: [
      'Can analyse large and complex climate datasets.',
      'Can identify patterns that are difficult to detect manually.',
      'Can support environmental planning and disaster preparation.'
    ],
    challenges: [
      'Climate data may be incomplete or inconsistent.',
      'Climate systems are extremely complex.',
      'Models require significant computing resources.'
    ]
  },

  'Artificial Intelligence': {
    introduction: 'Natural Language Processing (NLP) in scientific research uses artificial intelligence to help computers understand, analyse and work with human language in scientific publications.',
    howItWorks: 'NLP systems process scientific papers, abstracts and research documents. They identify important words, extract information, recognise relationships between concepts and help researchers organise large collections of scientific literature.',
    methods: [
      'Text Classification: Organising research papers into categories.',
      'Named Entity Recognition: Identifying scientific terms, people and organisations.',
      'Text Summarisation: Producing shorter versions of research documents.',
      'Semantic Search: Finding papers based on meaning rather than exact keywords.'
    ],
    applications: [
      'Searching scientific publications.',
      'Summarising research papers.',
      'Extracting important findings from documents.',
      'Discovering connections between research topics.'
    ],
    benefits: [
      'Saves time when reviewing large collections of papers.',
      'Makes scientific information easier to organise.',
      'Helps researchers discover related studies.'
    ],
    challenges: [
      'Scientific language can be highly technical.',
      'Models may misunderstand complex context.',
      'Automatically generated summaries need verification.'
    ]
  },

  'Data Science': {
    introduction: 'Data-driven approaches to renewable energy use data science techniques to understand, monitor and improve energy sources such as solar, wind and hydropower.',
    howItWorks: 'Researchers collect information such as weather conditions, solar radiation, wind speed and electricity consumption. Data analysis and predictive models help estimate energy production and improve how renewable energy systems are managed.',
    methods: [
      'Statistical Analysis: Understanding energy production patterns.',
      'Time Series Forecasting: Predicting future energy demand and supply.',
      'Machine Learning: Estimating solar and wind power generation.',
      'Data Visualisation: Presenting energy trends through charts and graphs.'
    ],
    applications: [
      'Predicting solar power generation.',
      'Forecasting wind energy production.',
      'Improving electricity grid management.',
      'Monitoring renewable energy system performance.'
    ],
    benefits: [
      'Can improve renewable energy planning.',
      'Helps reduce uncertainty in energy forecasting.',
      'Supports efficient use of available energy resources.'
    ],
    challenges: [
      'Weather conditions can change unexpectedly.',
      'Energy datasets may contain missing values.',
      'Accurate forecasting requires reliable data.'
    ]
  }
}

export default function ResearchInfo() {
  const location = useLocation()
  const navigate = useNavigate()
  const paper = location.state?.paper

  if (!paper) {
    return (
      <div className="dashboard-layout">
        <Sidebar />
        <main className="dashboard-main" style={{ padding: '30px', background: '#fff', color: '#1e293b' }}>
          <h1>Research Information</h1>
          <p>Please select a research paper first.</p>
          <button type="button" onClick={() => navigate('/discovery')}>
            Back to Discovery
          </button>
        </main>
      </div>
    )
  }

  const content = researchContent[paper.category]

  if (!content) {
    return (
      <div className="dashboard-layout">
        <Sidebar />
        <main className="dashboard-main" style={{ padding: '30px', background: '#fff', color: '#1e293b' }}>
          <h1>Research information is unavailable</h1>
          <p>No explanation is available for this category yet.</p>
          <button type="button" onClick={() => navigate('/paper-details', { state: { paper } })}>
            Back to Paper Details
          </button>
        </main>
      </div>
    )
  }

  const sections = [
    { title: 'How Does It Work?', icon: Settings, items: [content.howItWorks] },
    { title: 'Methods and Technologies', icon: BookOpen, items: content.methods },
    { title: 'Real-World Applications', icon: Target, items: content.applications },
    { title: 'Benefits', icon: Lightbulb, items: content.benefits },
    { title: 'Challenges', icon: Settings, items: content.challenges }
  ]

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
          onClick={() => navigate('/paper-details', { state: { paper } })}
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
          <ArrowLeft size={18} /> Back to Paper Details
        </button>

        <section style={{ maxWidth: '900px', margin: '35px auto' }}>
          <span style={{ color: '#64748b', fontWeight: '700' }}>
            RESEARCH EXPLORATION
          </span>

          <h1 style={{ color: '#0f172a', marginTop: '15px', fontSize: '32px' }}>
            {paper.title}
          </h1>

          <p style={{ color: '#64748b', marginTop: '12px' }}>
            {paper.category} · {paper.authors}
          </p>

          <div style={{
            marginTop: '30px',
            padding: '25px',
            background: '#eff6ff',
            borderRadius: '12px',
            color: '#1e293b',
            lineHeight: '1.8'
          }}>
            <h2 style={{ color: '#1d4ed8' }}>Introduction</h2>
            <p>{content.introduction}</p>
          </div>

          {sections.map((section) => {
            const Icon = section.icon

            return (
              <div
                key={section.title}
                style={{
                  marginTop: '25px',
                  padding: '25px',
                  background: '#f8fafc',
                  border: '1px solid #e2e8f0',
                  borderRadius: '12px',
                  color: '#334155'
                }}
              >
                <h2 style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '10px',
                  color: '#0f172a',
                  marginBottom: '15px'
                }}>
                  <Icon size={22} />
                  {section.title}
                </h2>

                {section.items.map((item, index) => (
                  <p key={index} style={{
                    lineHeight: '1.8',
                    marginBottom: '12px',
                    color: '#334155'
                  }}>
                    {section.items.length > 1 ? `• ${item}` : item}
                  </p>
                ))}
              </div>
            )
          })}
        </section>
      </main>
    </div>
  )
}
