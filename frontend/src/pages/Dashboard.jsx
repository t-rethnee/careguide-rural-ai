import { Link } from 'react-router-dom'
import { ArrowRight, MessageCircle, ShieldCheck } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

function Dashboard() {
  const { user } = useAuth()
  const displayName = user?.full_name?.trim()

  return (
    <>
      <section className="flex flex-col justify-between gap-5 border-b border-slate-200 pb-6 md:flex-row md:items-end">
        <div>
          <p className="text-sm font-medium text-teal-700">আজকের দিনটি ভালো কাটুক</p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            স্বাগতম{displayName ? `, ${displayName}` : ''}
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600 sm:text-base">
            স্বাস্থ্যতথ্য, প্রেসক্রিপশন ব্যাখ্যা এবং আগের কথোপকথন—সবকিছু এক জায়গায়।
          </p>
        </div>
        <Link to="/assistant" className="inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-lg bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-800 focus:outline-none focus:ring-4 focus:ring-teal-100">
          <MessageCircle size={18} /> AI সহকারীর সাথে কথা বলুন <ArrowRight size={17} />
        </Link>
      </section>

      <section className="mt-8">
        <aside className="rounded-xl border border-teal-100 bg-teal-50/70 p-5">
          <div className="flex items-center gap-2 text-teal-800"><ShieldCheck size={19} /><h2 className="text-sm font-bold">স্বাস্থ্যতথ্য ব্যবহারে মনে রাখুন</h2></div>
          <p className="mt-3 text-sm leading-6 text-slate-700">
            CareGuide সাধারণ স্বাস্থ্যতথ্য বুঝতে সহায়তা করে। জরুরি অবস্থা বা চিকিৎসার প্রয়োজনে যোগ্য চিকিৎসকের পরামর্শ নিন।
          </p>
        </aside>
      </section>
    </>
  )
}

export default Dashboard
