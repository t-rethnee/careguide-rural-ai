import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import {
  Activity,
  ArrowRight,
  BookOpenText,
  Building2,
  ChevronRight,
  FileText,
  HeartPulse,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageCircle,
  PanelLeftClose,
  PanelLeftOpen,
  ShieldCheck,
  Stethoscope,
  Send,
  UserRound,
  X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import api from '../services/api'

const navigation = [
  { label: 'হাসপাতাল খুঁজুন', to: '/facilities', icon: Building2 },
  { label: 'ড্যাশবোর্ড', to: '/dashboard', icon: LayoutDashboard },
  { label: 'AI স্বাস্থ্য সহকারী', to: '/assistant', icon: Stethoscope },
  { label: 'প্রেসক্রিপশন ব্যাখ্যা', to: '/prescription', icon: FileText },
  { label: 'কথোপকথনের ইতিহাস', to: '/assistant', icon: History },
]

const quickActions = [
  {
    title: 'AI স্বাস্থ্য সহকারী',
    description: 'স্বাস্থ্যবিষয়ক প্রশ্ন করুন, বাংলায় উত্তর পান।',
    to: '/assistant',
    icon: MessageCircle,
  },
  {
    title: 'প্রেসক্রিপশন ব্যাখ্যা',
    description: 'প্রেসক্রিপশনের লেখা যাচাই করে সহজ ব্যাখ্যা দেখুন।',
    to: '/prescription',
    icon: FileText,
  },
  {
    title: 'কথোপকথনের ইতিহাস',
    description: 'আগের আলোচনা খুলুন এবং সেখান থেকে চালিয়ে যান।',
    to: '/assistant',
    icon: BookOpenText,
  },
]

const formatDate = (value) => {
  if (!value) return 'তারিখ পাওয়া যায়নি'
  return new Date(value).toLocaleString('bn-BD', {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
}

function Dashboard() {
  const { user, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [overview, setOverview] = useState({ conversations: null, prescriptions: null, reports: null })
  const [recentConversations, setRecentConversations] = useState([])
  const [recentStatus, setRecentStatus] = useState('loading')
  const [facilities, setFacilities] = useState([])
  const [facilityLoadError, setFacilityLoadError] = useState(false)
  const [reportCategory, setReportCategory] = useState('facility_name_address')
  const [reportFacilityId, setReportFacilityId] = useState('')
  const [reportDescription, setReportDescription] = useState('')
  const [reportSubmitting, setReportSubmitting] = useState(false)
  const [reportMessage, setReportMessage] = useState('')
  const [reportError, setReportError] = useState('')

  const facilityReportCategories = ['facility_name_address', 'facility_contact', 'other_facility']
  const reportOptions = {
    facility_name_address: { label: 'প্রতিষ্ঠানের নাম বা ঠিকানা ভুল', reportType: 'outdated_facility_information' },
    facility_contact: { label: 'ফোন বা যোগাযোগের তথ্য ভুল/পুরোনো', reportType: 'outdated_facility_information' },
    healthcare_information: { label: 'স্বাস্থ্যবিষয়ক তথ্য ভুল', reportType: 'incorrect_ai_information' },
    other_facility: { label: 'প্রতিষ্ঠান-সম্পর্কিত অন্য সমস্যা', reportType: 'outdated_facility_information' },
  }
  const requiresFacility = facilityReportCategories.includes(reportCategory)

  useEffect(() => {
    if (user?.role !== 'user') return

    let mounted = true
    api.get('/api/facilities/search')
      .then((response) => {
        if (mounted) setFacilities(Array.isArray(response.data) ? response.data : [])
      })
      .catch(() => {
        if (mounted) setFacilityLoadError(true)
      })

    return () => { mounted = false }
  }, [user?.role])

  const handleReportSubmit = async (event) => {
    event.preventDefault()
    setReportMessage('')
    setReportError('')

    const description = reportDescription.trim()
    if (description.length < 5) {
      setReportError('অনুগ্রহ করে অন্তত ৫ অক্ষরে সমস্যাটি লিখুন।')
      return
    }
    if (requiresFacility && !reportFacilityId) {
      setReportError('যে প্রতিষ্ঠানের তথ্য জানাচ্ছেন, সেটি নির্বাচন করুন।')
      return
    }

    const category = reportOptions[reportCategory]
    const facilityLabel = facilities.find((facility) => String(facility.id) === reportFacilityId)?.name_bangla
      || facilities.find((facility) => String(facility.id) === reportFacilityId)?.name
    const reportText = `সমস্যার ধরন: ${category.label}${facilityLabel ? `\nপ্রতিষ্ঠান: ${facilityLabel}` : ''}\n\nবিবরণ: ${description}`
    if (reportText.length > 3000) {
      setReportError('বিবরণটি একটু সংক্ষিপ্ত করুন, তারপর আবার জমা দিন।')
      return
    }

    try {
      setReportSubmitting(true)
      await api.post('/api/reports/', {
        report_type: category.reportType,
        description: reportText,
        facility_id: reportFacilityId ? Number(reportFacilityId) : null,
      })
      setReportDescription('')
      setReportFacilityId('')
      setReportMessage('আপনার প্রতিবেদন জমা হয়েছে। প্রশাসক এটি পর্যালোচনা করবেন।')
      setOverview((current) => ({
        ...current,
        reports: current.reports === null ? null : current.reports + 1,
      }))
    } catch {
      setReportError('প্রতিবেদন জমা হয়নি। আপনার তথ্য দেখে আবার চেষ্টা করুন।')
    } finally {
      setReportSubmitting(false)
    }
  }

  const displayName = user?.full_name?.trim()
  const initials = displayName?.charAt(0)?.toLocaleUpperCase('bn-BD') || 'ব'

  useEffect(() => {
    let mounted = true

    const loadOverview = async () => {
      const [conversationResult, prescriptionResult, reportResult] = await Promise.allSettled([
        api.get('/api/assistant/conversations', { params: { offset: 0, limit: 5 } }),
        api.get('/api/prescriptions/history', { params: { offset: 0, limit: 1 } }),
        api.get('/api/reports/', { params: { offset: 0, limit: 1 } }),
      ])

      if (!mounted) return

      setOverview({
        conversations: conversationResult.status === 'fulfilled' ? conversationResult.value.data.total : null,
        prescriptions: prescriptionResult.status === 'fulfilled' ? prescriptionResult.value.data.total : null,
        reports: reportResult.status === 'fulfilled' ? reportResult.value.data.total : null,
      })

      if (conversationResult.status === 'fulfilled') {
        setRecentConversations(conversationResult.value.data.conversations || [])
        setRecentStatus('ready')
      } else {
        setRecentStatus('error')
      }
    }

    loadOverview()
    return () => { mounted = false }
  }, [])

  const handleLogout = () => {
    logout()
    navigate('/login', { replace: true })
  }

  const stats = [
    { label: 'কথোপকথন', value: overview.conversations, icon: MessageCircle, note: 'মোট আলোচনা' },
    { label: 'সংরক্ষিত প্রেসক্রিপশন', value: overview.prescriptions, icon: FileText, note: 'ব্যাখ্যার ইতিহাস' },
    { label: 'জমা দেওয়া রিপোর্ট', value: overview.reports, icon: Activity, note: 'আপনার রিপোর্ট' },
  ]

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800">
      <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-3">
          <button
            type="button"
            onClick={() => setMobileMenuOpen(true)}
            className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 md:hidden"
            aria-label="মেনু খুলুন"
          >
            <Menu size={21} />
          </button>
          <Link to="/dashboard" className="flex shrink-0 items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-teal-700 text-white"><HeartPulse size={21} /></span>
            <span className="hidden text-lg font-bold tracking-tight text-slate-900 sm:block">CareGuide</span>
          </Link>
          <span className="hidden h-6 w-px bg-slate-200 sm:block" />
          <div className="hidden min-w-0 sm:block">
            <p className="truncate text-sm font-semibold text-slate-800">ড্যাশবোর্ড</p>
            <p className="text-xs text-slate-500">CareGuide Rural AI</p>
          </div>
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          <div className="hidden text-right sm:block">
            <p className="max-w-48 truncate text-sm font-semibold text-slate-800">{displayName || 'ব্যবহারকারী'}</p>
            <p className="text-xs text-slate-500">স্বাস্থ্য সহায়তা</p>
          </div>
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-teal-100 text-sm font-bold text-teal-800" aria-label={`ব্যবহারকারী ${initials}`}>
            {initials}
          </div>
          <button type="button" onClick={handleLogout} className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-slate-200 px-3 text-sm font-medium text-slate-700 transition hover:bg-slate-50" aria-label="লগআউট">
            <LogOut size={17} />
            <span className="hidden sm:inline">লগআউট</span>
          </button>
        </div>
      </header>

      {mobileMenuOpen && <button type="button" className="fixed inset-0 z-40 bg-slate-950/40 md:hidden" aria-label="মেনু বন্ধ করুন" onClick={() => setMobileMenuOpen(false)} />}

      <div className="flex min-h-[calc(100vh-4rem)]">
        <aside className={`fixed inset-y-0 left-0 z-50 mt-16 flex w-[min(84vw,280px)] flex-col border-r border-slate-200 bg-white transition-all duration-200 md:sticky md:top-16 md:mt-0 md:h-[calc(100vh-4rem)] md:w-[76px] ${sidebarCollapsed ? 'lg:w-[76px]' : 'lg:w-60'} ${mobileMenuOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0'}`}>
          <div className="flex h-14 items-center justify-between px-4 md:hidden">
            <span className="text-sm font-semibold text-slate-700">মেনু</span>
            <button type="button" onClick={() => setMobileMenuOpen(false)} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" aria-label="বন্ধ করুন"><X size={19} /></button>
          </div>
          <div className="hidden h-14 items-center justify-end px-3 lg:flex">
            <button type="button" onClick={() => setSidebarCollapsed((value) => !value)} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" aria-label={sidebarCollapsed ? 'সাইডবার বড় করুন' : 'সাইডবার ছোট করুন'} title={sidebarCollapsed ? 'সাইডবার বড় করুন' : 'সাইডবার ছোট করুন'}>
              {sidebarCollapsed ? <PanelLeftOpen size={19} /> : <PanelLeftClose size={19} />}
            </button>
          </div>
          <nav className="space-y-1 px-3 py-2" aria-label="প্রধান নেভিগেশন">
            {navigation.map(({ label, to, icon: Icon }, index) => {
              const active = location.pathname === to && (to !== '/assistant' || index === 2)
              return (
                <Link
                  key={label}
                  to={to}
                  onClick={() => setMobileMenuOpen(false)}
                  title={sidebarCollapsed ? label : undefined}
                  aria-current={active ? 'page' : undefined}
                  className={`flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-medium transition ${active ? 'bg-teal-50 text-teal-800 ring-1 ring-inset ring-teal-100' : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'} md:justify-center md:px-0 lg:justify-start ${sidebarCollapsed ? 'lg:px-0' : 'lg:px-3'}`}
                >
                  <Icon size={19} className="shrink-0" />
                  <span className={sidebarCollapsed ? 'lg:hidden' : 'md:hidden lg:inline'}>{label}</span>
                  {active && !sidebarCollapsed && <ChevronRight size={16} className="ml-auto text-teal-700" />}
                </Link>
              )
            })}
          </nav>
          <div className="mt-auto border-t border-slate-100 p-4">
              <div className={`flex items-center gap-3 rounded-xl bg-slate-50 p-3 md:justify-center md:p-1 lg:justify-start lg:p-3 ${sidebarCollapsed ? 'lg:justify-center lg:p-1' : ''}`}>
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white text-slate-600 ring-1 ring-slate-200"><UserRound size={18} /></div>
              <div className={`min-w-0 ${sidebarCollapsed ? 'lg:hidden' : 'md:hidden lg:block'}`}>
                <p className="truncate text-sm font-semibold text-slate-800">{displayName || 'ব্যবহারকারী'}</p>
                <p className="truncate text-xs text-slate-500">{user?.email || 'CareGuide অ্যাকাউন্ট'}</p>
              </div>
            </div>
            <button type="button" onClick={handleLogout} className={`mt-2 flex min-h-10 w-full items-center gap-3 rounded-lg px-3 text-sm font-medium text-slate-600 hover:bg-red-50 hover:text-red-700 md:justify-center md:px-0 lg:justify-start ${sidebarCollapsed ? 'lg:px-0' : 'lg:px-3'}`}>
              <LogOut size={18} className="shrink-0" /><span className={sidebarCollapsed ? 'lg:hidden' : 'md:hidden lg:inline'}>লগআউট</span>
            </button>
          </div>
        </aside>

        <main className="min-w-0 flex-1 px-4 py-6 sm:px-6 sm:py-8 xl:px-10">
          <div className="mx-auto max-w-6xl">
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

            <section className="mt-6" aria-labelledby="overview-title">
              <div className="mb-3 flex items-center justify-between">
                <h2 id="overview-title" className="text-base font-bold text-slate-900">এক নজরে</h2>
                <span className="text-xs text-slate-500">আপনার অ্যাকাউন্টের তথ্য</span>
              </div>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {stats.map(({ label, value, icon: Icon, note }) => (
                  <article key={label} className="flex items-center gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-teal-700"><Icon size={21} /></div>
                    <div className="min-w-0">
                      <p className="text-sm text-slate-500">{label}</p>
                      <p className="mt-0.5 text-xl font-bold tabular-nums text-slate-900">{value === null ? '—' : value}</p>
                    </div>
                    <span className="ml-auto hidden text-xs text-slate-400 sm:block">{note}</span>
                  </article>
                ))}
              </div>
            </section>

            <section className="mt-8" aria-labelledby="quick-access-title">
              <div className="mb-3 flex items-end justify-between gap-3">
                <div>
                  <h2 id="quick-access-title" className="text-base font-bold text-slate-900">দ্রুত সেবা</h2>
                  <p className="mt-1 text-sm text-slate-500">প্রয়োজনীয় সেবায় সরাসরি যান</p>
                </div>
              </div>
              <div className="grid gap-3 md:grid-cols-3">
                {quickActions.map(({ title, description, to, icon: Icon }) => (
                  <Link key={title} to={to} className="group flex min-h-36 items-start gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-teal-200 hover:shadow-md focus:outline-none focus:ring-4 focus:ring-teal-100">
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-teal-50 text-teal-700"><Icon size={20} /></span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-center justify-between gap-2 font-semibold text-slate-900">{title}<ArrowRight size={16} className="shrink-0 text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-teal-700" /></span>
                      <span className="mt-1.5 block text-sm leading-6 text-slate-600">{description}</span>
                    </span>
                  </Link>
                ))}
              </div>
            </section>

            <section className="mt-8 grid gap-4 xl:grid-cols-[1.6fr_1fr]">
              <article className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
                  <div>
                    <h2 className="font-bold text-slate-900">সাম্প্রতিক কথোপকথন</h2>
                    <p className="mt-0.5 text-xs text-slate-500">আপনার সাম্প্রতিক স্বাস্থ্য আলোচনা</p>
                  </div>
                  <Link to="/assistant" className="inline-flex shrink-0 items-center gap-1 text-sm font-semibold text-teal-700 hover:text-teal-900">সব দেখুন <ArrowRight size={15} /></Link>
                </div>
                {recentStatus === 'loading' ? (
                  <div className="space-y-3 p-5" aria-label="কথোপকথন লোড হচ্ছে"><div className="h-4 w-2/3 animate-pulse rounded bg-slate-100" /><div className="h-4 w-1/2 animate-pulse rounded bg-slate-100" /></div>
                ) : recentStatus === 'error' ? (
                  <p className="px-5 py-8 text-center text-sm text-slate-500">সাম্প্রতিক কথোপকথন এখন আনা যাচ্ছে না।</p>
                ) : recentConversations.length === 0 ? (
                  <div className="px-5 py-8 text-center">
                    <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-500"><MessageCircle size={19} /></div>
                    <p className="mt-3 text-sm font-medium text-slate-700">এখনও কোনো কথোপকথন নেই</p>
                    <Link to="/assistant" className="mt-2 inline-flex items-center gap-1 text-sm font-semibold text-teal-700 hover:text-teal-900">প্রথম প্রশ্নটি করুন <ArrowRight size={15} /></Link>
                  </div>
                ) : (
                  <ul className="divide-y divide-slate-100">
                    {recentConversations.map((conversation) => (
                      <li key={conversation.id}>
                        <div className="flex items-center gap-3 px-5 py-3.5">
                          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-600"><MessageCircle size={17} /></span>
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-sm font-medium text-slate-800">{conversation.title || 'স্বাস্থ্যবিষয়ক কথোপকথন'}</span>
                            <span className="mt-0.5 block text-xs text-slate-500">হালনাগাদ: {formatDate(conversation.updated_at)}</span>
                          </span>
                          <ChevronRight size={17} className="shrink-0 text-slate-400" />
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </article>

              <aside className="rounded-xl border border-teal-100 bg-teal-50/70 p-5">
                <div className="flex items-center gap-2 text-teal-800"><ShieldCheck size={19} /><h2 className="text-sm font-bold">স্বাস্থ্যতথ্য ব্যবহারে মনে রাখুন</h2></div>
                <p className="mt-3 text-sm leading-6 text-slate-700">
                  CareGuide সাধারণ স্বাস্থ্যতথ্য বুঝতে সহায়তা করে। জরুরি অবস্থা বা চিকিৎসার প্রয়োজনে যোগ্য চিকিৎসকের পরামর্শ নিন।
                </p>
              </aside>
            </section>

            {user?.role === 'user' && (
              <section className="mt-8 rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="report-title">
                <div className="mb-5">
                  <h2 id="report-title" className="text-lg font-bold text-slate-900">ভুল তথ্যের প্রতিবেদন</h2>
                  <p className="mt-1 text-sm leading-6 text-slate-600">কোনো প্রতিষ্ঠানের বা স্বাস্থ্যবিষয়ক তথ্য ভুল হলে আমাদের জানান।</p>
                </div>
                {reportMessage && <p role="status" className="mb-4 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">{reportMessage}</p>}
                {reportError && <p role="alert" className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{reportError}</p>}
                <form onSubmit={handleReportSubmit} className="space-y-4">
                  <div>
                    <label htmlFor="report-category" className="mb-1.5 block text-sm font-medium text-slate-700">সমস্যার ধরন</label>
                    <select id="report-category" value={reportCategory} onChange={(event) => setReportCategory(event.target.value)} className="min-h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-100">
                      {Object.entries(reportOptions).map(([value, option]) => <option key={value} value={value}>{option.label}</option>)}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="report-facility" className="mb-1.5 block text-sm font-medium text-slate-700">প্রতিষ্ঠান{requiresFacility ? ' (প্রয়োজনীয়)' : ' (ঐচ্ছিক)'}</label>
                    <select id="report-facility" value={reportFacilityId} onChange={(event) => setReportFacilityId(event.target.value)} className="min-h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-100">
                      <option value="">প্রতিষ্ঠান নির্বাচন করুন</option>
                      {facilities.map((facility) => <option key={facility.id} value={facility.id}>{facility.name_bangla || facility.name}{facility.upazila ? ` — ${facility.upazila}` : ''}</option>)}
                    </select>
                    {facilityLoadError && <p className="mt-1 text-xs text-amber-700">প্রতিষ্ঠানের তালিকা আনা যায়নি। পরে আবার চেষ্টা করুন।</p>}
                  </div>
                  <div>
                    <label htmlFor="report-description" className="mb-1.5 block text-sm font-medium text-slate-700">সমস্যার বিবরণ</label>
                    <textarea id="report-description" value={reportDescription} onChange={(event) => setReportDescription(event.target.value)} required minLength={5} maxLength={3000} rows={4} placeholder="কোন তথ্যটি ভুল বা পুরোনো, সহজভাবে লিখুন" className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm leading-6 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-100" />
                    <p className="mt-1 text-xs text-slate-500">৫ থেকে ৩০০০ অক্ষরের মধ্যে লিখুন।</p>
                  </div>
                  <button type="submit" disabled={reportSubmitting} className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-lg bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60 sm:w-auto">
                    <Send size={17} />{reportSubmitting ? 'জমা হচ্ছে…' : 'প্রতিবেদন জমা দিন'}
                  </button>
                </form>
              </section>
            )}

            <footer className="mt-8 flex flex-col gap-2 border-t border-slate-200 pt-4 text-xs text-slate-500 sm:flex-row sm:items-center sm:justify-between">
              <span>CareGuide Rural AI</span>
              <span>সাধারণ স্বাস্থ্যতথ্যের সহায়ক</span>
            </footer>
          </div>
        </main>
      </div>
    </div>
  )
}

export default Dashboard
