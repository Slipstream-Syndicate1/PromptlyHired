import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'
import './DemoBanner.css'

/**
 * Shown on every page while signed in to the shared sample account, so a
 * visitor knows why their changes are refused and how to get their own account.
 */
export default function DemoBanner() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  if (!user?.is_demo) return null

  const signUp = async () => {
    // Sign-up is only reachable signed out.
    await logout()
    navigate('/signup')
  }

  return (
    <div className="demo-banner" role="status">
      <span>
        You’re looking around a sample account. Browse freely; changes aren’t saved.
      </span>
      <button type="button" className="btn primary demo-banner-action" onClick={signUp}>
        Sign up free
      </button>
    </div>
  )
}

/**
 * The /demo link: signs a visitor straight in to the sample account, so it can
 * go on a resume or in a README. Someone already signed in just goes home.
 */
export function DemoStart() {
  const { user, startDemo } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const started = useRef(false)

  useEffect(() => {
    if (user) {
      navigate('/', { replace: true })
      return
    }
    // Stops React's development double-mount from signing in twice.
    if (started.current) return
    started.current = true
    startDemo().catch((err) => setError(err.message))
  }, [user, startDemo, navigate])

  if (error) {
    return (
      <div className="auth">
        <div className="auth-card">
          <div className="alert error">{error}</div>
          <button type="button" className="btn block" onClick={() => navigate('/login')}>
            Go to sign in
          </button>
        </div>
      </div>
    )
  }
  return <div className="boot">Opening the sample account… this can take a minute if the server was asleep.</div>
}
