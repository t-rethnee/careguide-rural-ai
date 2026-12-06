import { Link } from 'react-router-dom'
import { useRef, useState } from 'react'
import { ArrowRight, BookOpen, ChevronDown, CircleHelp, LoaderCircle, MessageCircle, ShieldCheck } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import api from '../services/api'

const faqQuestions = [
  'ডায়রিয়া হলে কী করণীয়?',
  'শিশুর নিউমোনিয়ার লক্ষণ কী কী?',
  'গর্ভাবস্থায় কখন চিকিৎসকের পরামর্শ নিতে হবে?',
  'ডেঙ্গুর সাধারণ লক্ষণ কী?',
]

function Dashboard() {
  const { user } = useAuth()
  const displayName = user?.full_name?.trim()
  const [openQuestion, setOpenQuestion] = useState(null)
  const [answers, setAnswers] = useState({})
  const [loadingQuestions, setLoadingQuestions] = useState(() => new Set())
  const [failedQuestions, setFailedQuestions] = useState({})
  const answerCache = useRef(new Map())
  const pendingQuestions = useRef(new Set())

  const fetchAnswer = async (question) => {
    if (pendingQuestions.current.has(question)) return
    pendingQuestions.current.add(question)
    setLoadingQuestions((current) => new Set(current).add(question))
    setFailedQuestions((current) => ({ ...current, [question]: false }))
    try {
      const { data } = await api.post('/api/assistant/faq', { question })
      if (typeof data?.answer !== 'string' || !data.answer.trim()) {
        throw new Error('FAQ answer was empty')
      }
      const result = {
        answer: data.answer,
        sources: Array.isArray(data?.sources) ? data.sources : [],
      }
      answerCache.current.set(question, result)
      setAnswers((current) => ({ ...current, [question]: result }))
    } catch {
      setFailedQuestions((current) => ({ ...current, [question]: true }))
    } finally {
      pendingQuestions.current.delete(question)
      setLoadingQuestions((current) => {
        const next = new Set(current)
        next.delete(question)
        return next
      })
    }
  }

  const toggleQuestion = async (question) => {
    if (openQuestion === question) {
      setOpenQuestion(null)
      return
    }
    setOpenQuestion(question)
    if (answerCache.current.has(question)) return
    await fetchAnswer(question)
  }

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

      <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7" aria-labelledby="faq-heading">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-teal-800"><CircleHelp size={22} aria-hidden="true" /></span>
          <div>
            <h2 id="faq-heading" className="text-lg font-bold text-slate-900 sm:text-xl">সাধারণ জিজ্ঞাসা (FAQ)</h2>
          </div>
        </div>
        <div className="mt-5 divide-y divide-slate-100 rounded-xl border border-slate-200">
          {faqQuestions.map((question) => {
            const isOpen = openQuestion === question
            const isLoading = loadingQuestions.has(question)
            const result = answers[question]
            return (
              <article key={question}>
                <h3>
                  <button type="button" onClick={() => toggleQuestion(question)} aria-expanded={isOpen} className="flex min-h-14 w-full items-center justify-between gap-4 px-4 py-3 text-left text-sm font-semibold text-slate-800 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-inset focus:ring-teal-600 sm:px-5 sm:text-base">
                    <span>{question}</span>
                    <ChevronDown size={19} aria-hidden="true" className={`shrink-0 text-teal-700 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
                  </button>
                </h3>
                {isOpen && (
                  <div className="border-t border-slate-100 bg-slate-50/70 px-4 py-4 sm:px-5" aria-live="polite">
                    {isLoading && <p className="flex items-center gap-2 text-sm text-teal-800"><LoaderCircle size={18} className="animate-spin" aria-hidden="true" /> যাচাইকৃত উত্তর খোঁজা হচ্ছে…</p>}
                    {!isLoading && failedQuestions[question] && <div role="alert" className="text-sm leading-6 text-red-800"><p>উত্তর আনা যায়নি। সংযোগ পরীক্ষা করে আবার চেষ্টা করুন।</p><button type="button" onClick={() => fetchAnswer(question)} className="mt-2 min-h-10 rounded-lg border border-red-300 bg-white px-3 font-semibold hover:bg-red-50">আবার চেষ্টা করুন</button></div>}
                    {!isLoading && !failedQuestions[question] && result && <>
                      <p className="whitespace-pre-line text-sm leading-7 text-slate-700 sm:text-base">{result.answer}</p>
                      {result.sources.length > 0 && <div className="mt-4 border-t border-slate-200 pt-3">
                        <p className="flex items-center gap-2 text-xs font-bold text-slate-600"><BookOpen size={15} aria-hidden="true" /> তথ্যসূত্র</p>
                        <ul className="mt-2 space-y-1 text-sm text-slate-600">{result.sources.map((source, index) => <li key={`${source.name}-${index}`}><span>{source.name}</span>{source.pages?.length > 0 && <span> · পৃষ্ঠা {source.pages.join(', ')}</span>}</li>)}</ul>
                      </div>}
                    </>}
                  </div>
                )}
              </article>
            )
          })}
        </div>
      </section>
    </>
  )
}

export default Dashboard
