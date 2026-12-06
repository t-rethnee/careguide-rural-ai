import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowLeft,
  Building2,
  ChevronRight,
  LoaderCircle,
  Mail,
  MapPin,
  Phone,
  PhoneCall,
  RefreshCw,
  Search,
  ShieldCheck,
  X,
} from 'lucide-react'
import api from '../services/api'

const locationText = (facility) => [
  facility.address,
  facility.area_name,
  facility.upazila,
  facility.district,
].filter(Boolean).join(', ')

const emergencyContactType = (value) => {
  const normalized = value?.trim().toLocaleLowerCase()
  const labels = {
    ambulance: 'অ্যাম্বুলেন্স',
    emergency: 'জরুরি বিভাগ',
    'emergency department': 'জরুরি বিভাগ',
  }
  return labels[normalized] || value
}

function EmergencyContactsSection({ contacts, status }) {
  return (
    <section className="mx-auto mt-7 max-w-5xl rounded-2xl border border-rose-100 bg-white p-4 shadow-sm sm:p-5" aria-labelledby="emergency-contacts-title" aria-live="polite">
      <div className="flex items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-rose-50 text-rose-700"><PhoneCall size={20} aria-hidden="true" /></span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 id="emergency-contacts-title" className="font-bold text-slate-900">জরুরি যোগাযোগ</h2>
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-1 text-xs font-semibold text-emerald-800"><ShieldCheck size={13} aria-hidden="true" />যাচাইকৃত নম্বর</span>
          </div>
          {status === 'loading' ? (
            <p className="mt-2 text-sm text-slate-500">তথ্য আনা হচ্ছে…</p>
          ) : status === 'error' ? (
            <p className="mt-2 text-sm leading-6 text-slate-600">জরুরি যোগাযোগের তথ্য এখন আনা যাচ্ছে না। পরে আবার চেষ্টা করুন।</p>
          ) : contacts.length === 0 ? (
            <p className="mt-2 text-sm leading-6 text-slate-600">বর্তমানে কোনো যাচাইকৃত জরুরি যোগাযোগের নম্বর পাওয়া যায়নি। যাচাইকৃত তথ্য যুক্ত হলে এখানে দেখানো হবে।</p>
          ) : (
            <ul className="mt-3 grid gap-3 sm:grid-cols-2">
              {contacts.map((contact) => (
                <li key={contact.id} className="rounded-xl border border-slate-200 p-3">
                  <p className="font-semibold text-slate-900">{contact.contact_name || emergencyContactType(contact.contact_type)}</p>
                  <p className="mt-0.5 text-sm text-slate-600">ধরন: {emergencyContactType(contact.contact_type)}</p>
                  <a href={`tel:${contact.contact_number}`} className="mt-2 inline-flex min-h-10 items-center gap-2 font-semibold text-teal-800 underline underline-offset-2"><Phone size={16} aria-hidden="true" />{contact.contact_number}</a>
                  {contact.facility && <p className="mt-1 text-sm leading-5 text-slate-600">প্রতিষ্ঠান: {contact.facility.name_bangla || contact.facility.name}</p>}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </section>
  )
}

function FacilityCard({ facility, onViewDetails }) {
  const location = locationText(facility)

  return (
    <article className="flex h-full flex-col rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-teal-200 hover:shadow-md sm:p-6">
      <div className="flex items-start gap-3">
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-teal-700">
          <Building2 size={21} aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="break-words text-lg font-bold leading-7 text-slate-900">{facility.name}</h2>
          {facility.name_bangla && facility.name_bangla !== facility.name && (
            <p className="mt-0.5 break-words text-sm text-slate-600">{facility.name_bangla}</p>
          )}
          {facility.facility_type && (
            <span className="mt-2 inline-flex rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">
              {facility.facility_type}
            </span>
          )}
        </div>
      </div>

      {location && (
        <p className="mt-5 flex items-start gap-2 text-sm leading-6 text-slate-600">
          <MapPin size={17} className="mt-1 shrink-0 text-teal-700" aria-hidden="true" />
          <span>{location}</span>
        </p>
      )}
      {facility.contact_number && (
        <a href={`tel:${facility.contact_number}`} className="mt-2 flex min-h-10 items-center gap-2 text-sm font-medium text-teal-800 hover:text-teal-950">
          <Phone size={16} aria-hidden="true" />
          <span>{facility.contact_number}</span>
        </a>
      )}

      {facility.matched_services?.length > 0 && (
        <div className="mt-4 rounded-xl bg-teal-50 p-3">
          <h3 className="text-sm font-semibold text-teal-900">মিলেছে এমন সেবা</h3>
          <ul className="mt-2 space-y-2">
            {facility.matched_services.map((service) => (
              <li
                key={`${service.service_name}-${service.service_category}`}
                className="text-sm text-slate-800"
              >
                <span className="font-medium">{service.service_name}</span>
                <span className="ml-2 inline-flex rounded-full bg-white px-2 py-0.5 text-xs text-slate-600">
                  {service.service_category === 'facility_function'
                    ? 'প্রতিষ্ঠানের সেবা'
                    : service.service_category === 'clinical_department'
                      ? 'চিকিৎসা বিভাগ'
                      : service.service_category}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <button
        type="button"
        onClick={() => onViewDetails(facility.id)}
        className="mt-auto inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border border-teal-200 bg-teal-50 px-4 py-2.5 text-sm font-semibold text-teal-800 transition hover:bg-teal-100 focus:outline-none focus:ring-4 focus:ring-teal-100 sm:mt-5"
      >
        বিস্তারিত দেখুন <ChevronRight size={17} aria-hidden="true" />
      </button>
    </article>
  )
}

function DetailRow({ label, children, icon: Icon }) {
  if (!children) return null
  return (
    <div className="flex items-start gap-3 border-b border-slate-100 py-4 last:border-b-0">
      {Icon && <Icon size={18} className="mt-0.5 shrink-0 text-teal-700" aria-hidden="true" />}
      <div className="min-w-0">
        <dt className="text-xs font-medium text-slate-500">{label}</dt>
        <dd className="mt-1 break-words text-sm leading-6 text-slate-800">{children}</dd>
      </div>
    </div>
  )
}

function FacilityDetails({ facility, onClose }) {
  const [detail, setDetail] = useState(null)
  const [detailStatus, setDetailStatus] = useState('loading')
  const [detailError, setDetailError] = useState(false)

  useEffect(() => {
    const controller = new AbortController()

    api.get(`/api/facilities/${facility.id}`, { signal: controller.signal })
      .then(({ data }) => {
        setDetail(data)
        setDetailStatus('ready')
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setDetailError(true)
          setDetailStatus('error')
        }
      })

    return () => controller.abort()
  }, [facility.id])

  useEffect(() => {
    const handleEscape = (event) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleEscape)
    return () => window.removeEventListener('keydown', handleEscape)
  }, [onClose])

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-950/50 p-0 sm:items-center sm:p-4"
      onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="facility-detail-title"
        className="max-h-[92vh] w-full overflow-y-auto rounded-t-2xl bg-white shadow-2xl sm:max-w-xl sm:rounded-2xl"
      >
        <div className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-slate-100 bg-white px-5 py-4 sm:px-6">
          <div className="min-w-0">
            <p className="text-xs font-semibold text-teal-700">স্বাস্থ্যসেবা কেন্দ্র</p>
            <h2 id="facility-detail-title" className="mt-1 break-words text-lg font-bold text-slate-900">{facility.name}</h2>
          </div>
          <button type="button" onClick={onClose} className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-800" aria-label="বন্ধ করুন">
            <X size={20} />
          </button>
        </div>

        <div className="px-5 py-2 sm:px-6">
          {detailStatus === 'loading' && (
            <div className="flex min-h-40 flex-col items-center justify-center gap-3 text-center text-sm text-slate-600" role="status">
              <LoaderCircle size={28} className="animate-spin text-teal-700" aria-hidden="true" />
              বিস্তারিত তথ্য আনা হচ্ছে...
            </div>
          )}
          {detailError && (
            <div className="my-5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm leading-6 text-red-800" role="alert">
              এই প্রতিষ্ঠানের বিস্তারিত তথ্য এখন পাওয়া যাচ্ছে না। পরে আবার চেষ্টা করুন।
            </div>
          )}
          {detail && (
            <>
              {detail.name_bangla && detail.name_bangla !== detail.name && (
                <p className="mt-4 text-sm text-slate-600">{detail.name_bangla}</p>
              )}
              <dl className="mt-2">
                <DetailRow label="প্রতিষ্ঠানের ধরন" icon={Building2}>{detail.facility_type}</DetailRow>
                <DetailRow label="ঠিকানা ও অবস্থান" icon={MapPin}>{locationText(detail)}</DetailRow>
                <DetailRow label="ফোন নম্বর" icon={Phone}>
                  {detail.contact_number && <a className="font-medium text-teal-800 underline decoration-teal-300 underline-offset-2" href={`tel:${detail.contact_number}`}>{detail.contact_number}</a>}
                </DetailRow>
                <DetailRow label="ইমেইল" icon={Mail}>
                  {detail.email && <a className="font-medium text-teal-800 underline decoration-teal-300 underline-offset-2" href={`mailto:${detail.email}`}>{detail.email}</a>}
                </DetailRow>
                {(detail.latitude != null || detail.longitude != null) && (
                  <DetailRow label="অবস্থানাঙ্ক" icon={MapPin}>
                    {[detail.latitude, detail.longitude].filter((value) => value != null).join(', ')}
                  </DetailRow>
                )}
              </dl>
            </>
          )}
        </div>
      </section>
    </div>
  )
}

function HealthcareFacilities() {
  const [location, setLocation] = useState('')
  const [service, setService] = useState('')
  const [searchMode, setSearchMode] = useState('location')
  const [searchedTerm, setSearchedTerm] = useState('')
  const [searchedMode, setSearchedMode] = useState('location')
  const [facilities, setFacilities] = useState([])
  const [searchStatus, setSearchStatus] = useState('idle')
  const [searchError, setSearchError] = useState(false)
  const [selectedFacility, setSelectedFacility] = useState(null)
  const [emergencyContacts, setEmergencyContacts] = useState([])
  const [emergencyContactStatus, setEmergencyContactStatus] = useState('loading')
  const searchController = useRef(null)

  useEffect(() => () => searchController.current?.abort(), [])

  useEffect(() => {
    let active = true
    api.get('/api/emergency-contacts/')
      .then(({ data }) => {
        if (!active) return
        setEmergencyContacts(Array.isArray(data)
          ? data.filter((contact) => contact?.is_verified === true)
          : [])
        setEmergencyContactStatus('ready')
      })
      .catch(() => {
        if (active) setEmergencyContactStatus('error')
      })
    return () => { active = false }
  }, [])

  const searchFacilities = async (term, mode = searchMode) => {
    const query = term.trim()
    if (!query) return

    searchController.current?.abort()
    const controller = new AbortController()
    searchController.current = controller
    setSearchedTerm(query)
    setSearchedMode(mode)
    setSearchStatus('loading')
    setSearchError(false)

    try {
      const { data } = await api.get('/api/facilities/search', {
        params: mode === 'location' ? { location: query } : { service: query },
        signal: controller.signal,
      })
      setFacilities(data)
      setSearchStatus('ready')
    } catch {
      if (controller.signal.aborted) return
      setFacilities([])
      setSearchError(true)
      setSearchStatus('error')
    }
  }

  const handleSubmit = (event) => {
    event.preventDefault()
    searchFacilities(searchMode === 'location' ? location : service, searchMode)
  }

  const handleClear = () => {
    searchController.current?.abort()
    setLocation('')
    setService('')
    setSearchedTerm('')
    setSearchedMode(searchMode)
    setFacilities([])
    setSearchError(false)
    setSearchStatus('idle')
    setSelectedFacility(null)
  }

  const handleModeChange = (mode) => {
    searchController.current?.abort()
    setSearchMode(mode)
    setFacilities([])
    setSearchedTerm('')
    setSearchedMode(mode)
    setSearchError(false)
    setSearchStatus('idle')
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex min-h-16 max-w-6xl items-center justify-between gap-3 px-4 sm:px-6">
          <Link to="/dashboard" className="inline-flex min-h-11 items-center gap-2 rounded-lg pr-2 text-sm font-semibold text-slate-700 hover:text-teal-800 focus:outline-none focus:ring-4 focus:ring-teal-100">
            <ArrowLeft size={18} aria-hidden="true" />
            <span className="hidden sm:inline">ড্যাশবোর্ডে ফিরুন</span>
            <span className="sm:hidden">ফিরে যান</span>
          </Link>
          <Link to="/dashboard" className="text-base font-bold tracking-tight text-teal-800">CareGuide</Link>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-7 sm:px-6 sm:py-10">
        <section className="mx-auto max-w-3xl text-center">
          <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-teal-100 text-teal-800">
            <Building2 size={27} aria-hidden="true" />
          </span>
          <h1 className="mt-4 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">হাসপাতাল ও স্বাস্থ্যকেন্দ্র খুঁজুন</h1>
          <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-slate-600 sm:text-base">
            আপনার এলাকার নাম, উপজেলা বা জেলার নাম লিখে কাছাকাছি স্বাস্থ্যসেবা কেন্দ্র খুঁজুন।
          </p>

          <form onSubmit={handleSubmit} className="mt-6 rounded-2xl border border-slate-200 bg-white p-3 shadow-sm sm:p-4">
            <label htmlFor="facility-location" className="mb-2 block text-left text-sm font-semibold text-slate-800">এলাকার নাম</label>
            <div className="flex flex-col gap-2 sm:flex-row">
              <div className="relative min-w-0 flex-1">
                <MapPin size={18} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden="true" />
                <input
                  id="facility-location"
                  type="search"
                  value={location}
                  onChange={(event) => setLocation(event.target.value)}
                  onKeyDown={(event) => { if (event.key === 'Escape') setLocation('') }}
                  placeholder="যেমন: সাভার, ধামরাই বা ঢাকা"
                  autoComplete="address-level2"
                  className="min-h-12 w-full rounded-xl border border-slate-300 bg-white py-3 pl-10 pr-3 text-base text-slate-900 outline-none placeholder:text-slate-400 focus:border-teal-600 focus:ring-4 focus:ring-teal-100"
                />
              </div>
              <button
                type="submit"
                disabled={!location.trim() || searchStatus === 'loading'}
                className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-teal-700 px-5 py-3 text-sm font-semibold text-white transition hover:bg-teal-800 focus:outline-none focus:ring-4 focus:ring-teal-200 disabled:cursor-not-allowed disabled:bg-teal-300 sm:min-w-32"
              >
                {searchStatus === 'loading' ? <LoaderCircle size={18} className="animate-spin" aria-hidden="true" /> : <Search size={18} aria-hidden="true" />}
                খুঁজুন
              </button>
              {(location || searchStatus !== 'idle') && (
                <button
                  type="button"
                  onClick={handleClear}
                  className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 focus:outline-none focus:ring-4 focus:ring-slate-100"
                >
                  <X size={17} aria-hidden="true" /> মুছুন
                </button>
              )}
            </div>
          </form>
        </section>

        <EmergencyContactsSection contacts={emergencyContacts} status={emergencyContactStatus} />

        <section className="mx-auto mt-7 max-w-5xl" aria-live="polite" aria-busy={searchStatus === 'loading'}>
          {searchStatus === 'idle' && (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center sm:py-12">
              <MapPin size={25} className="mx-auto text-teal-700" aria-hidden="true" />
              <p className="mt-3 text-sm font-semibold text-slate-800">এলাকার নাম লিখে খোঁজা শুরু করুন</p>
              <p className="mt-1 text-sm text-slate-500">এলাকা, উপজেলা বা জেলার নাম ব্যবহার করতে পারেন।</p>
            </div>
          )}

          {searchStatus === 'loading' && (
            <div className="flex min-h-48 flex-col items-center justify-center gap-3 rounded-2xl border border-slate-200 bg-white text-center text-sm text-slate-600" role="status">
              <LoaderCircle size={30} className="animate-spin text-teal-700" aria-hidden="true" />
              <span>স্বাস্থ্যকেন্দ্র খোঁজা হচ্ছে...</span>
            </div>
          )}

          {searchError && (
            <div className="rounded-2xl border border-red-200 bg-red-50 p-5 text-center sm:p-7" role="alert">
              <p className="font-semibold text-red-900">তথ্য আনা যায়নি</p>
              <p className="mt-1 text-sm leading-6 text-red-800">ইন্টারনেট সংযোগ পরীক্ষা করে আবার চেষ্টা করুন।</p>
              <button type="button" onClick={() => searchFacilities(searchedLocation)} className="mt-4 inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-semibold text-red-900 hover:bg-red-100 focus:outline-none focus:ring-4 focus:ring-red-100">
                <RefreshCw size={16} aria-hidden="true" /> আবার চেষ্টা করুন
              </button>
            </div>
          )}

          {searchStatus === 'ready' && facilities.length === 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white px-5 py-10 text-center sm:py-12">
              <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-amber-50 text-amber-700"><Search size={21} aria-hidden="true" /></span>
              <h2 className="mt-4 text-lg font-bold text-slate-900">এই এলাকায় কোনো স্বাস্থ্যকেন্দ্র পাওয়া যায়নি</h2>
              <p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-slate-600">এলাকার নামের বানান পরীক্ষা করে কাছের উপজেলা বা জেলার নাম দিয়ে আবার খুঁজুন।</p>
            </div>
          )}

          {searchStatus === 'ready' && facilities.length > 0 && (
            <>
              <div className="mb-4 flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">পাওয়া স্বাস্থ্যকেন্দ্র</h2>
                  <p className="mt-1 text-sm text-slate-600">“{searchedLocation}” এলাকায় {facilities.length}টি প্রতিষ্ঠান</p>
                </div>
              </div>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {facilities.map((facility) => (
                  <FacilityCard key={facility.id} facility={facility} onViewDetails={(id) => setSelectedFacility(facilities.find((item) => item.id === id))} />
                ))}
              </div>
            </>
          )}
        </section>
      </main>

      {selectedFacility && (
        <FacilityDetails
          key={selectedFacility.id}
          facility={selectedFacility}
          onClose={() => setSelectedFacility(null)}
        />
      )}
    </div>
  )
}

export default HealthcareFacilities
