import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import {
  Building2,
  ChevronRight,
  FileText,
  HeartPulse,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageCircle,
  PanelLeftClose,
  PanelLeftOpen,
  Stethoscope,
  UserRound,
  X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const navigation = [
  { label: 'হাসপাতাল খুঁজুন', to: '/facilities', icon: Building2 },
  { label: 'ড্যাশবোর্ড', to: '/dashboard', icon: LayoutDashboard },
  { label: 'AI স্বাস্থ্য সহকারী', to: '/assistant', icon: Stethoscope },
  { label: 'প্রেসক্রিপশন ব্যাখ্যা', to: '/prescription', icon: FileText },
  { label: 'রিপোর্ট', to: '/reports', icon: MessageCircle },
]

function DashboardLayout({ children }) {
  const { user, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const displayName = user?.full_name?.trim()
  const initials = displayName?.charAt(0)?.toLocaleUpperCase('bn-BD') || 'ব'
  const pageTitle = location.pathname === '/reports' ? 'রিপোর্ট' : 'ড্যাশবোর্ড'

  const handleLogout = () => {
    logout()
    navigate('/login', { replace: true })
  }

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
            <p className="truncate text-sm font-semibold text-slate-800">{pageTitle}</p>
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
            {navigation.map(({ label, to, icon: Icon }) => {
              const active = location.pathname === to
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
            {children}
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

export default DashboardLayout
