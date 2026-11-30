
import {
    Activity,
    BookOpen,
    Users,
    TrendingUp,
    FileText,
    Clock,
} from 'lucide-react'
import {
    BarChart,
    Bar,
    XAxis,
    YAxis,
    CartesianGrid,
    Tooltip,
    ResponsiveContainer,
    PieChart,
    Pie,
    Cell,
} from 'recharts'
import Sidebar from '../components/Sidebar'
import '../styles/Analytics.css'

const monthlyActivity = [
    { month: 'Jan', papers: 4 },
    { month: 'Feb', papers: 7 },
    { month: 'Mar', papers: 5 },
    { month: 'Apr', papers: 9 },
    { month: 'May', papers: 6 },
    { month: 'Jun', papers: 12 },
]

const projectDistribution = [
    { name: 'Completed', value: 35 },
    { name: 'In Progress', value: 45 },
    { name: 'Planning', value: 20 },
]

const chartColors = ['#8065C9', '#A994DB', '#D4C9EB']

export default function Analytics() {
    return (
        <div className="dashboard-layout">
            <Sidebar />

            <main className="dashboard-main analytics-page">
                <header className="analytics-header">
                    <span className="analytics-eyebrow">RESEARCH INSIGHTS</span>
                    <h1>Analytics Overview</h1>
                    <p>Monitor research activity and track your workspace progress.</p>
                </header>

                <section className="analytics-stats">
                    <article className="analytics-stat-card">
                        <div className="analytics-stat-icon purple">
                            <BookOpen size={21} />
                        </div>
                        <span>Total Papers</span>
                        <strong>24</strong>
                        <small>Sample dashboard data</small>
                    </article>

                    <article className="analytics-stat-card">
                        <div className="analytics-stat-icon blue">
                            <Users size={21} />
                        </div>
                        <span>Team Members</span>
                        <strong>4</strong>
                        <small>Workspace members</small>
                    </article>

                    <article className="analytics-stat-card">
                        <div className="analytics-stat-icon green">
                            <Activity size={21} />
                        </div>
                        <span>Active Projects</span>
                        <strong>3</strong>
                        <small>Sample dashboard data</small>
                    </article>

                    <article className="analytics-stat-card">
                        <div className="analytics-stat-icon orange">
                            <TrendingUp size={21} />
                        </div>
                        <span>Completed Projects</span>
                        <strong>5</strong>
                        <small>Sample dashboard data</small>
                    </article>
                </section>

                <section className="analytics-chart-grid">
                    <article className="analytics-panel activity-panel">
                        <div className="analytics-panel-heading">
                            <div>
                                <h2>Research Activity</h2>
                                <p>Monthly paper activity</p>
                            </div>
                            <Activity size={20} />
                        </div>

                        <div className="analytics-chart">
                            <ResponsiveContainer width="100%" height="100%">
                                <BarChart data={monthlyActivity}>
                                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                    <XAxis dataKey="month" />
                                    <YAxis allowDecimals={false} />
                                    <Tooltip />
                                    <Bar
                                        dataKey="papers"
                                        fill="#8065C9"
                                        radius={[6, 6, 0, 0]}
                                    />
                                </BarChart>
                            </ResponsiveContainer>
                        </div>
                    </article>

                    <article className="analytics-panel distribution-panel">
                        <div className="analytics-panel-heading">
                            <div>
                                <h2>Project Distribution</h2>
                                <p>Illustrative project status split</p>
                            </div>
                            <FileText size={20} />
                        </div>

                        <div className="analytics-chart pie-chart">
                            <ResponsiveContainer width="100%" height="100%">
                                <PieChart>
                                    <Pie
                                        data={projectDistribution}
                                        dataKey="value"
                                        nameKey="name"
                                        cx="50%"
                                        cy="50%"
                                        outerRadius={85}
                                        label
                                    >
                                        {projectDistribution.map((entry, index) => (
                                            <Cell
                                                key={entry.name}
                                                fill={chartColors[index]}
                                            />
                                        ))}
                                    </Pie>
                                    <Tooltip />
                                </PieChart>
                            </ResponsiveContainer>
                        </div>

                        <div className="analytics-legend">
                            {projectDistribution.map((item, index) => (
                                <div key={item.name}>
                                    <span
                                        className="analytics-legend-dot"
                                        style={{ background: chartColors[index] }}
                                    />
                                    <span>{item.name}</span>
                                    <strong>{item.value}%</strong>
                                </div>
                            ))}
                        </div>
                    </article>
                </section>

                <section className="analytics-panel analytics-summary">
                    <div className="analytics-panel-heading">
                        <div>
                            <h2>Research Workspace Summary</h2>
                            <p>A quick overview of workspace activity.</p>
                        </div>
                        <Clock size={20} />
                    </div>

                    <div className="analytics-summary-row">
                        <div>
                            <span>Monthly research activity</span>
                            <strong>12 papers</strong>
                        </div>
                        <div>
                            <span>Project distribution</span>
                            <strong>3 categories</strong>
                        </div>
                        <div>
                            <span>Workspace team</span>
                            <strong>4 members</strong>
                        </div>
                    </div>

                    <p className="analytics-disclaimer">
                        These figures are demonstration data and are not connected to
                        live backend records yet.
                    </p>
                </section>
            </main>
        </div>
    )
}
