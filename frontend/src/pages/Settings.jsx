
import { useState } from 'react'
import {
    User,
    Bell,
    Palette,
    ShieldCheck,
    Save,
    Settings as SettingsIcon,
    Mail,
} from 'lucide-react'
import Sidebar from '../components/Sidebar'
import '../styles/Settings.css'

export default function Settings() {
    const [profile, setProfile] = useState({
        name: 'Dr. Researcher',
        email: 'researcher@example.com',
        role: 'Research Contributor',
    })

    const [preferences, setPreferences] = useState({
        emailNotifications: true,
        researchUpdates: true,
        collaborationAlerts: false,
        darkMode: true,
        profileVisibility: true,
    })

    const [saved, setSaved] = useState(false)

    const updateProfile = (event) => {
        const { name, value } = event.target
        setProfile((previous) => ({
            ...previous,
            [name]: value,
        }))
        setSaved(false)
    }

    const updatePreference = (name) => {
        setPreferences((previous) => ({
            ...previous,
            [name]: !previous[name],
        }))
        setSaved(false)
    }

    const handleSave = (event) => {
        event.preventDefault()
        setSaved(true)
    }

    return (
        <div className="dashboard-layout">
            <Sidebar />

            <main className="dashboard-main settings-page">
                <header className="settings-header">
                    <span className="settings-eyebrow">PREFERENCES & ACCOUNT</span>
                    <h1>Settings</h1>
                    <p>Manage your profile, notifications, and platform preferences.</p>
                </header>

                <form onSubmit={handleSave} className="settings-content">

                    <section className="settings-card">
                        <div className="settings-card-heading">
                            <div className="settings-icon purple">
                                <User size={21} />
                            </div>
                            <div>
                                <h2>Profile Information</h2>
                                <p>Manage your personal account details.</p>
                            </div>
                        </div>

                        <div className="settings-fields">
                            <label>
                                Full Name
                                <input
                                    type="text"
                                    name="name"
                                    value={profile.name}
                                    onChange={updateProfile}
                                    required
                                />
                            </label>

                            <label>
                                Email Address
                                <input
                                    type="email"
                                    name="email"
                                    value={profile.email}
                                    onChange={updateProfile}
                                    required
                                />
                            </label>

                            <label>
                                Research Role
                                <input
                                    type="text"
                                    name="role"
                                    value={profile.role}
                                    onChange={updateProfile}
                                />
                            </label>
                        </div>
                    </section>

                    <section className="settings-card">
                        <div className="settings-card-heading">
                            <div className="settings-icon blue">
                                <Bell size={21} />
                            </div>
                            <div>
                                <h2>Notifications</h2>
                                <p>Choose which updates you want to receive.</p>
                            </div>
                        </div>

                        <div className="settings-options">
                            <label className="settings-option">
                                <div>
                                    <strong>Email Notifications</strong>
                                    <p>Receive important updates through email.</p>
                                </div>
                                <input
                                    type="checkbox"
                                    checked={preferences.emailNotifications}
                                    onChange={() => updatePreference('emailNotifications')}
                                />
                            </label>

                            <label className="settings-option">
                                <div>
                                    <strong>Research Updates</strong>
                                    <p>Get notified about new research and papers.</p>
                                </div>
                                <input
                                    type="checkbox"
                                    checked={preferences.researchUpdates}
                                    onChange={() => updatePreference('researchUpdates')}
                                />
                            </label>

                            <label className="settings-option">
                                <div>
                                    <strong>Collaboration Alerts</strong>
                                    <p>Receive updates about team activity.</p>
                                </div>
                                <input
                                    type="checkbox"
                                    checked={preferences.collaborationAlerts}
                                    onChange={() => updatePreference('collaborationAlerts')}
                                />
                            </label>
                        </div>
                    </section>

                    <section className="settings-card">
                        <div className="settings-card-heading">
                            <div className="settings-icon orange">
                                <Palette size={21} />
                            </div>
                            <div>
                                <h2>Appearance</h2>
                                <p>Customize your research workspace.</p>
                            </div>
                        </div>

                        <label className="settings-option">
                            <div>
                                <strong>Dark Mode Preference</strong>
                                <p>Save your preference for a darker interface.</p>
                            </div>
                            <input
                                type="checkbox"
                                checked={preferences.darkMode}
                                onChange={() => updatePreference('darkMode')}
                            />
                        </label>
                    </section>

                    <section className="settings-card">
                        <div className="settings-card-heading">
                            <div className="settings-icon green">
                                <ShieldCheck size={21} />
                            </div>
                            <div>
                                <h2>Privacy & Security</h2>
                                <p>Control your profile visibility.</p>
                            </div>
                        </div>

                        <label className="settings-option">
                            <div>
                                <strong>Public Research Profile</strong>
                                <p>Allow other researchers to view your profile.</p>
                            </div>
                            <input
                                type="checkbox"
                                checked={preferences.profileVisibility}
                                onChange={() => updatePreference('profileVisibility')}
                            />
                        </label>
                    </section>

                    <div className="settings-footer">
                        <p>
                            {saved
                                ? 'Your changes are saved in this session.'
                                : 'Review your preferences before saving.'}
                        </p>

                        <button type="submit" className="settings-save-button">
                            <Save size={17} />
                            Save Changes
                        </button>
                    </div>

                    <p className="settings-demo-note">
                        <Mail size={14} />
                        Settings currently operate as a frontend preview. They are not
                        connected to account storage or backend services yet.
                    </p>
                </form>
            </main>
        </div>
    )
}
