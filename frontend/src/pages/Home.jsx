import { Link, useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  HeartPulse,
  LayoutDashboard,
  LogOut,
  Stethoscope,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

function Home() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="min-h-screen bg-[#f5faf8] text-slate-800">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4">
          <Link to="/" className="flex items-center gap-3 rounded focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-100">
            <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-teal-100 text-teal-700"><HeartPulse size={28} aria-hidden="true" /></span>
            <span className="text-2xl font-bold text-slate-800">CareGuide</span>
          </Link>

          {user && (
            <div className="flex items-center gap-2">
              <Link to={user.role === 'admin' ? '/admin' : '/dashboard'} className="flex min-h-11 items-center gap-2 rounded-lg bg-teal-700 px-4 py-2 font-semibold text-white transition hover:bg-teal-800 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-200">
                <LayoutDashboard size={19} aria-hidden="true" /><span className="hidden sm:inline">ড্যাশবোর্ড</span>
              </Link>
              <button type="button" onClick={handleLogout} className="flex min-h-11 items-center gap-2 rounded-lg border border-slate-300 px-4 py-2 font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-100">
                <LogOut size={19} aria-hidden="true" /><span className="hidden sm:inline">লগআউট</span>
              </button>
            </div>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5">
        <section id="home" className="grid items-center gap-10 py-12 sm:py-16 md:grid-cols-2 md:gap-12 lg:py-20">
          <div>
            <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-teal-100 bg-white px-4 py-2 text-sm font-semibold text-teal-800 shadow-sm">
              <HeartPulse size={17} aria-hidden="true" /> সবার জন্য স্বাস্থ্য সহায়তা
            </div>
            <h1 className="max-w-xl text-3xl font-bold leading-[1.3] tracking-tight text-slate-950 sm:text-5xl">
              আপনার স্বাস্থ্যসেবায় <span className="text-teal-700">নির্ভরযোগ্য ডিজিটাল সহায়তা</span>
            </h1>
            <p className="mt-5 max-w-xl text-base leading-8 text-slate-600 sm:text-lg">
              সহজ বাংলায় স্বাস্থ্যতথ্য জানুন এবং প্রয়োজনীয় স্বাস্থ্যসেবা খুঁজে পেতে দিকনির্দেশনা পান।
            </p>
            <div className="mt-7 flex flex-col gap-3 sm:flex-row">
              <Link to={user ? '/assistant' : '/register'} className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-teal-700 px-6 py-3 text-base font-bold text-white shadow-md shadow-teal-900/15 transition hover:-translate-y-0.5 hover:bg-teal-800 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-200">
                শুরু করুন <ArrowRight size={18} aria-hidden="true" />
              </Link>
              <Link to="/login" className="inline-flex min-h-12 items-center justify-center rounded-xl border-2 border-teal-700 bg-white px-6 py-3 text-base font-bold text-teal-800 transition hover:bg-teal-50 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-100">
                লগইন করুন
              </Link>
            </div>
          </div>

          <div className="relative mx-auto w-full max-w-[34rem] md:justify-self-end">
            <div role="img" aria-label="স্টেথোস্কোপের প্রতীকী চিত্র" className="flex aspect-[5/4] items-center justify-center overflow-hidden rounded-[2rem] border border-teal-100 bg-gradient-to-br from-sky-100 via-teal-50 to-emerald-100 p-6 sm:p-9">
              <div className="flex h-44 w-44 items-center justify-center rounded-full border-[10px] border-white bg-teal-700 text-white shadow-lg shadow-teal-900/15 sm:h-56 sm:w-56 sm:border-[14px]">
                <Stethoscope size={112} strokeWidth={1.35} aria-hidden="true" />
              </div>
            </div>
          </div>
        </section>

        <section id="about" className="mt-16 rounded-2xl border border-teal-100 bg-white p-6 sm:p-8">
          <h2 className="text-center text-2xl font-bold text-slate-800">স্বাস্থ্য বিষয়ে সচেতন থাকুন</h2>
          <p className="mx-auto mt-3 max-w-2xl text-center leading-7 text-slate-600">
            CareGuide আপনাকে স্বাস্থ্যবিষয়ক সাধারণ তথ্য বুঝতে সাহায্য করে। তবে জরুরি অবস্থা বা চিকিৎসার প্রয়োজনে অবশ্যই চিকিৎসকের পরামর্শ নিন।
          </p>
        </section>
      </main>

      <footer className="bg-[#123b5d] px-5 py-10 text-white sm:py-12">
        <div className="mx-auto grid max-w-6xl gap-8 sm:grid-cols-2 lg:grid-cols-[1.5fr_1fr_1fr] lg:gap-12">
          <div>
            <Link to="/" className="inline-flex items-center gap-3 rounded focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-white/30">
              <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-white/10 text-teal-200"><HeartPulse size={26} aria-hidden="true" /></span>
              <span className="text-2xl font-bold">CareGuide</span>
            </Link>
            <p className="mt-4 max-w-sm text-sm leading-7 text-sky-100">
              গ্রামীণ মানুষের জন্য সহজ বাংলায় স্বাস্থ্যতথ্য ও স্বাস্থ্যসেবা খুঁজে পেতে সহায়তা।
            </p>
          </div>
          <div>
            <h2 className="text-sm font-bold text-white">দ্রুত লিংক</h2>
            <nav aria-label="ফুটার নেভিগেশন" className="mt-4 flex flex-col items-start gap-3 text-sm text-sky-100">
              <a href="#home" className="rounded hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">হোম</a>
              <a href="#about" className="rounded hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">আমাদের সম্পর্কে</a>
            </nav>
          </div>
          <div>
            <h2 className="text-sm font-bold text-white">আপনার অ্যাকাউন্ট</h2>
            <nav aria-label="অ্যাকাউন্ট লিংক" className="mt-4 flex flex-col items-start gap-3 text-sm text-sky-100">
              <Link to="/login" className="rounded hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">লগইন</Link>
              <Link to="/register" className="rounded hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">নিবন্ধন</Link>
            </nav>
          </div>
        </div>
        <div className="mx-auto mt-8 flex max-w-6xl flex-col gap-2 border-t border-white/20 pt-5 text-xs text-sky-100 sm:flex-row sm:items-center sm:justify-between">
          <span>© {new Date().getFullYear()} CareGuide Rural AI</span>
          <span>সাধারণ স্বাস্থ্যতথ্য ও সেবার দিকনির্দেশনা</span>
        </div>
      </footer>
    </div>
  )
}

export default Home
