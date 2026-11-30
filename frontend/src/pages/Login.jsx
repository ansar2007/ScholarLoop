
import { useState } from 'react'
import {
    Mail,
    Lock,
    Eye,
    EyeOff,
    User,
    ArrowRight,
    BookOpen,
    Sparkles,
} from 'lucide-react'
import '../styles/Login.css'

export default function Login() {
    const [isLogin, setIsLogin] = useState(true)
    const [showPassword, setShowPassword] = useState(false)
    const [showConfirmPassword, setShowConfirmPassword] = useState(false)

    const [formData, setFormData] = useState({
        name: '',
        email: '',
        password: '',
        confirmPassword: '',
    })

    const [message, setMessage] = useState('')
    const [messageType, setMessageType] = useState('')

    const handleChange = (event) => {
        const { name, value } = event.target

        setFormData((previous) => ({
            ...previous,
            [name]: value,
        }))

        setMessage('')
    }

    const switchMode = () => {
        setIsLogin((previous) => !previous)
        setMessage('')
        setFormData({
            name: '',
            email: '',
            password: '',
            confirmPassword: '',
        })
    }

    const handleSubmit = (event) => {
        event.preventDefault()

        if (!formData.email.trim() || !formData.password) {
            setMessage('Please complete all required fields.')
            setMessageType('error')
            return
        }

        if (!isLogin && !formData.name.trim()) {
            setMessage('Please enter your full name.')
            setMessageType('error')
            return
        }

        if (!isLogin && formData.password.length < 8) {
            setMessage('Password must contain at least 8 characters.')
            setMessageType('error')
            return
        }

        if (!isLogin && formData.password !== formData.confirmPassword) {
            setMessage('Passwords do not match.')
            setMessageType('error')
            return
        }

        setMessage(
            isLogin
                ? 'Login interface validated. Authentication is not connected yet.'
                : 'Registration form validated. Account creation is not connected yet.'
        )

        setMessageType('success')
    }

    return (
        <main className="auth-page">
            <section className="auth-visual">
                <div className="auth-brand">
                    <div className="auth-brand-icon">
                        <BookOpen size={24} />
                    </div>
                    <span>ScholarLoop</span>
                </div>

                <div className="auth-visual-content">
                    <span className="auth-visual-label">
                        <Sparkles size={15} />
                        YOUR RESEARCH SPACE
                    </span>

                    <h1>
                        Discover.
                        <br />
                        Research.
                        <br />
                        <span>Innovate.</span>
                    </h1>

                    <p>
                        A smarter workspace for researchers to discover knowledge,
                        collaborate on ideas, and turn research into meaningful progress.
                    </p>

                    <div className="auth-visual-stats">
                        <div>
                            <strong>Explore</strong>
                            <span>Research papers</span>
                        </div>
                        <div>
                            <strong>Connect</strong>
                            <span>With researchers</span>
                        </div>
                        <div>
                            <strong>Create</strong>
                            <span>New possibilities</span>
                        </div>
                    </div>
                </div>

                <div className="auth-decoration decoration-one" />
                <div className="auth-decoration decoration-two" />

                <p className="auth-visual-footer">
                    Empowering the next generation of research.
                </p>
            </section>

            <section className="auth-form-section">
                <div className="auth-form-container">

                    <div className="auth-mobile-brand">
                        <BookOpen size={23} />
                        <span>ScholarLoop</span>
                    </div>

                    <div className="auth-heading">
                        <span className="auth-eyebrow">
                            {isLogin ? 'WELCOME BACK' : 'JOIN SCHOLARLOOP'}
                        </span>

                        <h2>
                            {isLogin ? 'Sign in to your account' : 'Create your account'}
                        </h2>

                        <p>
                            {isLogin
                                ? 'Continue your research journey with us.'
                                : 'Build your research workspace and get started.'}
                        </p>
                    </div>

                    <div className="auth-mode-switch">
                        <button
                            type="button"
                            className={isLogin ? 'active' : ''}
                            onClick={() => {
                                if (!isLogin) switchMode()
                            }}
                        >
                            Login
                        </button>

                        <button
                            type="button"
                            className={!isLogin ? 'active' : ''}
                            onClick={() => {
                                if (isLogin) switchMode()
                            }}
                        >
                            Sign Up
                        </button>
                    </div>

                    <form className="auth-form" onSubmit={handleSubmit}>

                        {!isLogin && (
                            <div className="auth-field">
                                <label htmlFor="auth-name">Full Name</label>
                                <div className="auth-input-wrapper">
                                    <User size={18} />
                                    <input
                                        id="auth-name"
                                        type="text"
                                        name="name"
                                        placeholder="Enter your full name"
                                        value={formData.name}
                                        onChange={handleChange}
                                        required
                                    />
                                </div>
                            </div>
                        )}

                        <div className="auth-field">
                            <label htmlFor="auth-email">Email Address</label>
                            <div className="auth-input-wrapper">
                                <Mail size={18} />
                                <input
                                    id="auth-email"
                                    type="email"
                                    name="email"
                                    placeholder="you@example.com"
                                    value={formData.email}
                                    onChange={handleChange}
                                    required
                                />
                            </div>
                        </div>

                        <div className="auth-field">
                            <label htmlFor="auth-password">Password</label>
                            <div className="auth-input-wrapper">
                                <Lock size={18} />
                                <input
                                    id="auth-password"
                                    type={showPassword ? 'text' : 'password'}
                                    name="password"
                                    placeholder="Enter your password"
                                    value={formData.password}
                                    onChange={handleChange}
                                    required
                                    minLength={isLogin ? undefined : 8}
                                />

                                <button
                                    type="button"
                                    className="auth-password-toggle"
                                    onClick={() => setShowPassword((previous) => !previous)}
                                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                                >
                                    {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                                </button>
                            </div>
                        </div>

                        {!isLogin && (
                            <div className="auth-field">
                                <label htmlFor="auth-confirm-password">
                                    Confirm Password
                                </label>

                                <div className="auth-input-wrapper">
                                    <Lock size={18} />
                                    <input
                                        id="auth-confirm-password"
                                        type={showConfirmPassword ? 'text' : 'password'}
                                        name="confirmPassword"
                                        placeholder="Confirm your password"
                                        value={formData.confirmPassword}
                                        onChange={handleChange}
                                        required
                                    />

                                    <button
                                        type="button"
                                        className="auth-password-toggle"
                                        onClick={() =>
                                            setShowConfirmPassword((previous) => !previous)
                                        }
                                        aria-label={
                                            showConfirmPassword
                                                ? 'Hide confirm password'
                                                : 'Show confirm password'
                                        }
                                    >
                                        {showConfirmPassword
                                            ? <EyeOff size={18} />
                                            : <Eye size={18} />}
                                    </button>
                                </div>
                            </div>
                        )}

                        {message && (
                            <div className={`auth-message ${messageType}`}>
                                {message}
                            </div>
                        )}

                        <button type="submit" className="auth-submit-button">
                            {isLogin ? 'Sign In' : 'Create Account'}
                            <ArrowRight size={18} />
                        </button>

                    </form>

                    <div className="auth-switch-text">
                        {isLogin
                            ? "Don't have an account?"
                            : 'Already have an account?'}

                        <button type="button" onClick={switchMode}>
                            {isLogin ? 'Sign Up' : 'Login'}
                        </button>
                    </div>

                    <p className="auth-terms">
                        By continuing, you agree to the platform's terms and privacy policy.
                    </p>

                </div>
            </section>
        </main>
    )
}
