
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { HeartPulse } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const formatValidationErrors = (detail) => {
  const messages = new Set()

  const inspect = (item, fieldHint = null) => {
    if (Array.isArray(item)) {
      item.forEach((entry) => inspect(entry, fieldHint))
      return
    }

    if (typeof item === 'string') {
      const message = item.toLowerCase()
      if (fieldHint === 'email' && /(valid|invalid|email)/.test(message)) {
        messages.add('Enter a valid email address.')
      } else if (fieldHint === 'email' && /(required|missing)/.test(message)) {
        messages.add('Email address is required.')
      } else if (fieldHint === 'password' && /(required|missing)/.test(message)) {
        messages.add('Password is required.')
      } else if (/email/.test(message) && /(valid|invalid)/.test(message)) {
        messages.add('Enter a valid email address.')
      } else if (/email/.test(message) && /(required|missing)/.test(message)) {
        messages.add('Email address is required.')
      } else if (/password/.test(message) && /(required|missing)/.test(message)) {
        messages.add('Password is required.')
      }
      return
    }

    if (!item || typeof item !== 'object') return

    const location = Array.isArray(item.loc) ? item.loc : []
    const field = item.field || location[location.length - 1] || fieldHint
    const message = item.msg ?? item.message ?? item.detail ?? item.error
    if (message !== undefined) {
      inspect(message, field)
      return
    }

    Object.entries(item).forEach(([key, value]) => inspect(value, key))
  }

  inspect(detail)
  return messages.size
    ? [...messages].join(' ')
    : 'Please check your email address and password.'
}

const getLoginErrorMessage = (error) => {
  const status = error.response?.status

  if (!error.response) {
    return 'Unable to connect. Check your internet connection and try again.'
  }
  if (status === 401) {
    return 'Email or password is incorrect.'
  }
  if (status === 422 || status === 400) {
    return formatValidationErrors(error.response.data?.detail)
  }
  if (status >= 500) {
    return 'Login is temporarily unavailable. Please try again later.'
  }

  return 'Unable to log in. Please check your details and try again.'
}

function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()

    setError('')

    if (!email.trim() || !password) {
      setError('Enter your email address and password.')
      return
    }

    setLoading(true)

    try {
      const user = await login(email.trim(), password)

      if (user.role === 'admin') {
        navigate('/admin', { replace: true })
      } else {
        navigate('/dashboard', { replace: true })
      }
    } catch (err) {
      setError(getLoginErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-5 py-10">

      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-7 shadow-sm">

        <Link to="/" className="flex items-center gap-2">
          <HeartPulse className="text-teal-700" size={28} />

          <span className="text-xl font-bold text-slate-800">
            CareGuide
          </span>
        </Link>

        <h1 className="mt-8 text-2xl font-bold text-slate-800">
          লগইন করুন
        </h1>

        <p className="mt-2 text-sm text-slate-500">
          আপনার অ্যাকাউন্টে প্রবেশ করুন।
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">

          <div>
            <label className="mb-2 block text-sm font-medium text-slate-700">
              ইমেইল ঠিকানা
            </label>

            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              placeholder="আপনার ইমেইল লিখুন"
              className="w-full rounded-lg border border-slate-300 px-4 py-3 outline-none focus:border-teal-600"
            />
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium text-slate-700">
              পাসওয়ার্ড
            </label>

            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              placeholder="আপনার পাসওয়ার্ড লিখুন"
              className="w-full rounded-lg border border-slate-300 px-4 py-3 outline-none focus:border-teal-600"
            />
          </div>

          {error && (
            <p className="rounded-lg bg-red-50 p-3 text-sm text-red-600">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-teal-700 py-3 font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            {loading ? 'লগইন হচ্ছে...' : 'লগইন'}
          </button>

        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          অ্যাকাউন্ট নেই?{' '}
          <Link
            to="/register"
            className="font-semibold text-teal-700"
          >
            নিবন্ধন করুন
          </Link>
        </p>

      </div>

    </div>
  )
}

export default Login
