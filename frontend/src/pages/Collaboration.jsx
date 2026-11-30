
import { useMemo, useState } from 'react'
import {
    Users,
    Plus,
    Search,
    Mail,
    FolderKanban,
    Clock,
    X,
    Send,
    UserPlus,
} from 'lucide-react'
import Sidebar from '../components/Sidebar'
import '../styles/Collaboration.css'

const initialProjects = [
    {
        id: 1,
        title: 'AI in Healthcare Research',
        description: 'Exploring machine learning applications in healthcare.',
        members: 4,
        status: 'In Progress',
        updated: 'Updated recently',
    },
    {
        id: 2,
        title: 'Climate Data Analysis',
        description: 'Studying climate patterns using research datasets.',
        members: 3,
        status: 'Planning',
        updated: 'Updated recently',
    },
]


const initialMembers = [
    {
        id: 1,
        name: 'Ansar',
        role: 'Project Lead',
        email: 'ansar@example.com',
    },
    {
        id: 2,
        name: 'Niharika',
        role: 'Research Contributor',
        email: 'niharika@example.com',
    },
    {
        id: 3,
        name: 'Piyali',
        role: 'Research Contributor',
        email: 'piyali@example.com',
    },
    {
        id: 4,
        name: 'Sohag',
        role: 'Research Contributor',
        email: 'sohag@example.com',
    },
]


export default function Collaboration() {
    const [projects, setProjects] = useState(initialProjects)
    const [members, setMembers] = useState(initialMembers)
    const [search, setSearch] = useState('')
    const [showProjectForm, setShowProjectForm] = useState(false)
    const [showInviteForm, setShowInviteForm] = useState(false)
    const [projectTitle, setProjectTitle] = useState('')
    const [projectDescription, setProjectDescription] = useState('')
    const [inviteEmail, setInviteEmail] = useState('')
    const [notice, setNotice] = useState('')

    const filteredProjects = useMemo(
        () =>
            projects.filter((project) =>
                project.title.toLowerCase().includes(search.toLowerCase())
            ),
        [projects, search]
    )

    const createProject = (event) => {
        event.preventDefault()

        if (!projectTitle.trim()) return

        setProjects((previous) => [
            {
                id: Date.now(),
                title: projectTitle.trim(),
                description: projectDescription.trim() || 'No description added yet.',
                members: 1,
                status: 'Planning',
                updated: 'Created just now',
            },
            ...previous,
        ])

        setProjectTitle('')
        setProjectDescription('')
        setShowProjectForm(false)
        setNotice('Project created successfully.')
    }

    const inviteMember = (event) => {
        event.preventDefault()

        const email = inviteEmail.trim().toLowerCase()

        if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
            setNotice('Please enter a valid email address.')
            return
        }

        if (members.some((member) => member.email.toLowerCase() === email)) {
            setNotice('This member is already listed.')
            return
        }

        setMembers((previous) => [
            ...previous,
            {
                id: Date.now(),
                name: email.split('@')[0],
                role: 'Invited Collaborator',
                email,
            },
        ])

        setInviteEmail('')
        setShowInviteForm(false)
        setNotice('Collaborator added to this local preview.')
    }

    return (
        <div className="dashboard-layout">
            <Sidebar />

            <main className="dashboard-main collaboration-page">
                <header className="collaboration-header">
                    <span className="collaboration-eyebrow">TEAM WORKSPACE</span>
                    <h1>Collaboration</h1>
                    <p>Bring researchers together and manage shared projects.</p>
                </header>

                <section className="collaboration-content">
                    {notice && (
                        <div className="collaboration-notice" role="status">
                            <span>{notice}</span>
                            <button onClick={() => setNotice('')} aria-label="Dismiss">
                                <X size={16} />
                            </button>
                        </div>
                    )}

                    <div className="collaboration-stats">
                        <article className="collaboration-stat">
                            <FolderKanban size={23} />
                            <div>
                                <strong>{projects.length}</strong>
                                <span>Shared Projects</span>
                            </div>
                        </article>

                        <article className="collaboration-stat">
                            <Users size={23} />
                            <div>
                                <strong>{members.length}</strong>
                                <span>Team Members</span>
                            </div>
                        </article>

                        <article className="collaboration-stat">
                            <Clock size={23} />
                            <div>
                                <strong>{projects.filter((p) => p.status === 'In Progress').length}</strong>
                                <span>Active Projects</span>
                            </div>
                        </article>
                    </div>

                    <section className="collaboration-section">
                        <div className="collaboration-section-heading">
                            <div>
                                <h2>Shared Projects</h2>
                                <p>Work together on research initiatives.</p>
                            </div>

                            <button
                                className="collaboration-primary-button"
                                onClick={() => setShowProjectForm((value) => !value)}
                            >
                                <Plus size={17} />
                                New Project
                            </button>
                        </div>

                        {showProjectForm && (
                            <form className="collaboration-form" onSubmit={createProject}>
                                <div className="collaboration-form-heading">
                                    <h3>Create a project</h3>
                                    <button type="button" onClick={() => setShowProjectForm(false)}>
                                        <X size={18} />
                                    </button>
                                </div>

                                <label htmlFor="project-title">Project title</label>
                                <input
                                    id="project-title"
                                    value={projectTitle}
                                    onChange={(event) => setProjectTitle(event.target.value)}
                                    placeholder="Enter project title"
                                    required
                                />

                                <label htmlFor="project-description">Description</label>
                                <textarea
                                    id="project-description"
                                    value={projectDescription}
                                    onChange={(event) => setProjectDescription(event.target.value)}
                                    placeholder="What is this project about?"
                                    rows="3"
                                />

                                <button className="collaboration-primary-button" type="submit">
                                    Create Project
                                </button>
                            </form>
                        )}

                        <div className="collaboration-search">
                            <Search size={18} />
                            <input
                                value={search}
                                onChange={(event) => setSearch(event.target.value)}
                                placeholder="Search shared projects..."
                            />
                        </div>

                        <div className="collaboration-project-grid">
                            {filteredProjects.length ? (
                                filteredProjects.map((project) => (
                                    <article className="collaboration-project-card" key={project.id}>
                                        <div className="collaboration-project-icon">
                                            <FolderKanban size={22} />
                                        </div>

                                        <span className={`collaboration-status ${project.status === 'In Progress' ? 'active' : ''}`}>
                                            {project.status}
                                        </span>

                                        <h3>{project.title}</h3>
                                        <p>{project.description}</p>

                                        <div className="collaboration-project-footer">
                                            <span><Users size={15} /> {project.members} members</span>
                                            <span>{project.updated}</span>
                                        </div>
                                    </article>
                                ))
                            ) : (
                                <div className="collaboration-empty">
                                    <FolderKanban size={30} />
                                    <h3>No projects found</h3>
                                    <p>Try another search or create a new project.</p>
                                </div>
                            )}
                        </div>
                    </section>

                    <section className="collaboration-section">
                        <div className="collaboration-section-heading">
                            <div>
                                <h2>Team Members</h2>
                                <p>People working in your research workspace.</p>
                            </div>

                            <button
                                className="collaboration-secondary-button"
                                onClick={() => setShowInviteForm((value) => !value)}
                            >
                                <UserPlus size={17} />
                                Invite Member
                            </button>
                        </div>

                        {showInviteForm && (
                            <form className="collaboration-invite-form" onSubmit={inviteMember}>
                                <Mail size={19} />
                                <input
                                    type="email"
                                    value={inviteEmail}
                                    onChange={(event) => setInviteEmail(event.target.value)}
                                    placeholder="Enter collaborator's email"
                                    required
                                />
                                <button type="submit"><Send size={16} /> Add</button>
                            </form>
                        )}

                        <div className="collaboration-member-list">
                            {members.map((member) => (
                                <article className="collaboration-member" key={member.id}>
                                    <div className="collaboration-avatar">
                                        {member.name.slice(0, 2).toUpperCase()}
                                    </div>
                                    <div className="collaboration-member-info">
                                        <strong>{member.name}</strong>
                                        <span>{member.role}</span>
                                        <small>{member.email}</small>
                                    </div>
                                </article>
                            ))}
                        </div>
                    </section>
                </section>
            </main>
        </div>
    )
}
