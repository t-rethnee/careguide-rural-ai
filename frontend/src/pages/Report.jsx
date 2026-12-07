import { useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, LoaderCircle, MessageSquareWarning } from 'lucide-react'
import api from '../services/api'

const PAGE_SIZE = 10
const facilityReportCategories = ['facility_name_address', 'facility_contact', 'other_facility']
const reportOptions = {
  facility_name_address: { label: 'প্রতিষ্ঠানের নাম বা ঠিকানা ভুল', reportType: 'outdated_facility_information' },
  facility_contact: { label: 'ফোন বা যোগাযোগের তথ্য ভুল/পুরোনো', reportType: 'outdated_facility_information' },
  healthcare_information: { label: 'স্বাস্থ্যবিষয়ক তথ্য ভুল', reportType: 'incorrect_ai_information' },
  other_facility: { label: 'প্রতিষ্ঠান-সম্পর্কিত অন্য সমস্যা', reportType: 'outdated_facility_information' },
}
const statusLabels = {
  pending: 'পর্যালোচনাধীন',
  reviewed: 'পর্যালোচনা হয়েছে',
  resolved: 'সমাধান হয়েছে',
  rejected: 'গ্রহণ করা হয়নি',
}

function Report() {
  const [facilities, setFacilities] = useState([])
  const [facilityLoadError, setFacilityLoadError] = useState(false)
  const [reportCategory, setReportCategory] = useState('facility_name_address')
  const [reportFacilityId, setReportFacilityId] = useState('')
  const [reportDescription, setReportDescription] = useState('')
  const [reportSubmitting, setReportSubmitting] = useState(false)
  const [reportMessage, setReportMessage] = useState('')
  const [reportError, setReportError] = useState('')
  const [reports, setReports] = useState([])
  const [reportsTotal, setReportsTotal] = useState(0)
  const [reportsPage, setReportsPage] = useState(0)
  const [historyRefresh, setHistoryRefresh] = useState(0)
  const [historyLoading, setHistoryLoading] = useState(true)
  const [historyError, setHistoryError] = useState('')

  const requiresFacility = facilityReportCategories.includes(reportCategory)

  useEffect(() => {
    let mounted = true
    api.get('/api/facilities/search')
      .then(({ data }) => {
        if (mounted) setFacilities(Array.isArray(data) ? data : [])
      })
      .catch(() => {
        if (mounted) setFacilityLoadError(true)
      })
    return () => { mounted = false }
  }, [])

  useEffect(() => {
    let mounted = true
    api.get('/api/reports/', {
      params: { offset: reportsPage * PAGE_SIZE, limit: PAGE_SIZE },
    })
      .then(({ data }) => {
        if (!mounted) return
        setReports(Array.isArray(data.reports) ? data.reports : [])
        setReportsTotal(Number(data.total) || 0)
        setHistoryError('')
      })
      .catch(() => {
        if (mounted) setHistoryError('রিপোর্টের ইতিহাস আনা যায়নি। পরে আবার চেষ্টা করুন।')
      })
      .finally(() => {
        if (mounted) setHistoryLoading(false)
      })
    return () => { mounted = false }
  }, [reportsPage, historyRefresh])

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
    const selectedFacility = facilities.find((facility) => String(facility.id) === reportFacilityId)
    const facilityLabel = selectedFacility?.name_bangla || selectedFacility?.name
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
      setHistoryLoading(true)
      if (reportsPage === 0) setHistoryRefresh((refresh) => refresh + 1)
      else setReportsPage(0)
    } catch {
      setReportError('প্রতিবেদন জমা হয়নি। আপনার তথ্য দেখে আবার চেষ্টা করুন।')
    } finally {
      setReportSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl">
      <header className="mb-6 border-b border-slate-200 pb-5">
        <div className="flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-teal-50 text-teal-700"><MessageSquareWarning size={22} /></span>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">রিপোর্ট</h1>
            <p className="mt-1 text-sm leading-6 text-slate-600">ভুল বা পুরোনো তথ্য জানালে আমরা তা পর্যালোচনা করতে পারব।</p>
          </div>
        </div>
      </header>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="report-form-title">
        <div className="mb-5">
          <h2 id="report-form-title" className="text-lg font-bold text-slate-900">ভুল তথ্যের প্রতিবেদন</h2>
          <p className="mt-1 text-sm leading-6 text-slate-600">কোনো প্রতিষ্ঠানের বা স্বাস্থ্যবিষয়ক তথ্য ভুল হলে আমাদের জানান।</p>
        </div>
        {reportMessage && <p role="status" className="mb-4 flex items-start gap-2 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800"><CheckCircle2 size={18} className="mt-0.5 shrink-0" />{reportMessage}</p>}
        {reportError && <p role="alert" className="mb-4 flex items-start gap-2 rounded-lg bg-red-50 p-3 text-sm text-red-700"><AlertCircle size={18} className="mt-0.5 shrink-0" />{reportError}</p>}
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
            {reportSubmitting && <LoaderCircle size={17} className="animate-spin" />}
            {reportSubmitting ? 'জমা হচ্ছে…' : 'প্রতিবেদন জমা দিন'}
          </button>
        </form>
      </section>

      <section className="mt-8" aria-labelledby="report-history-title">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2 id="report-history-title" className="text-lg font-bold text-slate-900">আপনার রিপোর্টের ইতিহাস</h2>
            <p className="mt-1 text-sm text-slate-500">জমা দেওয়া প্রতিবেদন ও তাদের অবস্থা</p>
          </div>
          {reportsTotal > 0 && <span className="text-sm text-slate-500">মোট {reportsTotal}টি</span>}
        </div>

        {historyLoading ? <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-600"><LoaderCircle size={18} className="animate-spin" /> রিপোর্টের ইতিহাস আনা হচ্ছে…</div> : historyError ? <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{historyError}</p> : reports.length === 0 ? <p className="rounded-xl border border-slate-200 bg-white p-5 text-sm leading-6 text-slate-600">এখনও কোনো রিপোর্ট জমা দেননি।</p> : <div className="space-y-3">
          {reports.map((report) => {
            const createdAt = report.created_at ? new Date(report.created_at) : null
            const dateLabel = createdAt && !Number.isNaN(createdAt.getTime())
              ? createdAt.toLocaleDateString('bn-BD', { year: 'numeric', month: 'long', day: 'numeric' })
              : ''
            return (
              <article key={report.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-slate-800">রিপোর্ট #{report.id}{dateLabel && <span className="ml-2 font-normal text-slate-500">· {dateLabel}</span>}</p>
                  <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800">{statusLabels[report.status] || report.status || 'পর্যালোচনাধীন'}</span>
                </div>
                <p className="mt-3 whitespace-pre-wrap break-words text-sm leading-6 text-slate-700">{report.description}</p>
              </article>
            )
          })}
        </div>}

        {reportsTotal > PAGE_SIZE && !historyLoading && !historyError && <div className="mt-4 flex items-center justify-between gap-3">
          <button type="button" onClick={() => { setHistoryLoading(true); setReportsPage((page) => Math.max(0, page - 1)) }} disabled={reportsPage === 0} className="min-h-10 rounded-lg border border-slate-300 px-4 text-sm font-medium text-slate-700 hover:bg-white disabled:cursor-not-allowed disabled:opacity-50">আগের রিপোর্ট</button>
          <span className="text-sm text-slate-500">পৃষ্ঠা {reportsPage + 1} / {Math.ceil(reportsTotal / PAGE_SIZE)}</span>
          <button type="button" onClick={() => { setHistoryLoading(true); setReportsPage((page) => page + 1) }} disabled={(reportsPage + 1) * PAGE_SIZE >= reportsTotal} className="min-h-10 rounded-lg border border-slate-300 px-4 text-sm font-medium text-slate-700 hover:bg-white disabled:cursor-not-allowed disabled:opacity-50">পরের রিপোর্ট</button>
        </div>}
      </section>
    </div>
  )
}

export default Report
