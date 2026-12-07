import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Camera, Check, CheckCircle2, CircleAlert, FileImage, FileText, ImagePlus, LoaderCircle, Plus, ShieldCheck, Trash2, UploadCloud } from 'lucide-react'
import DashboardLayout from '../components/DashboardLayout'
import api from '../services/api'

const MAX_FILE_SIZE = 10 * 1024 * 1024
const MEDICINE_FIELDS = [
  ['medicine_name', 'ওষুধের নাম'],
  ['strength', 'শক্তি / মাত্রা'],
  ['instructions', 'ব্যবহারের নির্দেশ'],
  ['duration', 'ব্যবহারের সময়কাল'],
]
const FIELD_LABELS = Object.fromEntries(MEDICINE_FIELDS)

function apiErrorMessage(error) {
  const status = error?.response?.status
  const code = error?.response?.data?.detail?.code
  if (code === 'NOT_A_PRESCRIPTION') return 'আপলোড করা ছবিটি প্রেসক্রিপশন নয়। অনুগ্রহ করে প্রেসক্রিপশনের ছবি দিন।'
  if (code === 'UNREADABLE_PRESCRIPTION') return 'প্রেসক্রিপশনের লেখাটি স্পষ্টভাবে পড়া যাচ্ছে না। অনুগ্রহ করে আরও পরিষ্কার ছবি আপলোড করুন।'
  if (status === 401) return 'আপনার সেশনের মেয়াদ শেষ হয়েছে। আবার লগইন করে চেষ্টা করুন।'
  if (status === 422) return 'তথ্য সম্পূর্ণ নয় বা নিশ্চিত করা হয়নি। তথ্য দেখে আবার চেষ্টা করুন।'
  if (status === 413) return 'ছবির আকার ১০ মেগাবাইটের বেশি। ছোট ছবি নির্বাচন করুন।'
  if (status === 400) return 'ছবিটি পড়া যায়নি। JPG, JPEG বা PNG ছবি ব্যবহার করুন।'
  if (status >= 500) return 'সার্ভারে সমস্যা হয়েছে। কিছুক্ষণ পরে আবার চেষ্টা করুন।'
  return 'অনুরোধটি সম্পন্ন হয়নি। ইন্টারনেট সংযোগ দেখে আবার চেষ্টা করুন।'
}

function PrescriptionExplanation() {
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState('')
  const [ocr, setOcr] = useState(null)
  const [medicines, setMedicines] = useState([])
  const [otherInstructions, setOtherInstructions] = useState([])
  const [confirmed, setConfirmed] = useState(false)
  const [verifiedPayload, setVerifiedPayload] = useState(null)
  const [explanation, setExplanation] = useState(null)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const cameraInputRef = useRef(null)
  const galleryInputRef = useRef(null)

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview) }, [preview])

  const hasReview = Boolean(ocr)
  const globalUncertainty = useMemo(() => ocr?.uncertain_fields ?? [], [ocr])

  const chooseFile = (candidate) => {
    setError('')
    if (!candidate) return
    const ext = candidate.name.split('.').pop()?.toLowerCase()
    if (!['jpg', 'jpeg', 'png'].includes(ext) || !['image/jpeg', 'image/png'].includes(candidate.type)) {
      setError('শুধু JPG, JPEG বা PNG ছবি নির্বাচন করুন।')
      return
    }
    if (candidate.size > MAX_FILE_SIZE) {
      setError('ছবির আকার ১০ মেগাবাইটের মধ্যে হতে হবে।')
      return
    }
    if (preview) URL.revokeObjectURL(preview)
    setFile(candidate)
    setPreview(URL.createObjectURL(candidate))
    setOcr(null)
    setMedicines([])
    setOtherInstructions([])
    setConfirmed(false)
    setVerifiedPayload(null)
    setExplanation(null)
  }

  const upload = async () => {
    if (!file) return
    setBusy('upload')
    setError('')
    const form = new FormData()
    form.append('file', file)
    try {
      const { data } = await api.post('/api/prescriptions/upload', form)
      setOcr(data)
      setMedicines((data.medicines ?? []).map((item) => ({
        medicine_name: item.medicine_name ?? '',
        strength: item.strength ?? '',
        instructions: item.instructions ?? '',
        duration: item.duration ?? '',
        uncertain_fields: item.uncertain_fields ?? [],
      })))
      setOtherInstructions(data.other_instructions ?? [])
    } catch (requestError) {
      setError(apiErrorMessage(requestError))
    } finally {
      setBusy('')
    }
  }

  const updateMedicine = (index, field, value) => {
    setMedicines((current) => current.map((medicine, i) => {
      if (i !== index) return medicine
      const uncertain = new Set(medicine.uncertain_fields)
      if (value.trim()) uncertain.delete(field)
      return { ...medicine, [field]: value, uncertain_fields: [...uncertain] }
    }))
    setVerifiedPayload(null)
    setExplanation(null)
  }

  const verify = async () => {
    const payload = {
      medicines: medicines.map((medicine) => ({
        medicine_name: medicine.medicine_name.trim() || null,
        strength: medicine.strength.trim() || null,
        instructions: medicine.instructions.trim() || null,
        duration: medicine.duration.trim() || null,
        uncertain_fields: medicine.uncertain_fields,
      })),
      other_instructions: otherInstructions.map((text) => text.trim()).filter(Boolean),
      confirmed: true,
    }
    setBusy('verify')
    setError('')
    try {
      const { data } = await api.post('/api/prescriptions/verify', payload)
      setVerifiedPayload(data)
      setExplanation(null)
    } catch (requestError) {
      setError(apiErrorMessage(requestError))
    } finally {
      setBusy('')
    }
  }

  const explain = async () => {
    if (!verifiedPayload) return
    setBusy('explain')
    setError('')
    try {
      const { data } = await api.post('/api/prescriptions/explain', verifiedPayload)
      setExplanation(data)
    } catch (requestError) {
      setError(apiErrorMessage(requestError))
    } finally {
      setBusy('')
    }
  }

  const reset = () => {
    if (preview) URL.revokeObjectURL(preview)
    setFile(null); setPreview(''); setOcr(null); setMedicines([]); setOtherInstructions([])
    setConfirmed(false); setVerifiedPayload(null); setExplanation(null); setError('')
  }

  const buttonClass = 'inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-teal-700 px-5 py-3 font-semibold text-white hover:bg-teal-800 disabled:cursor-not-allowed disabled:bg-slate-400'
  const fieldClass = 'mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-3 text-slate-800 outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-100'

  return (
    <DashboardLayout>
      <div className="mx-auto max-w-4xl px-4 py-2 sm:px-6 sm:py-4">
        <Link to="/dashboard" className="inline-flex items-center gap-2 py-2 font-medium text-teal-800 hover:underline"><ArrowLeft size={18} /> ড্যাশবোর্ডে ফিরুন</Link>
        <header className="mt-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
          <div className="flex items-start gap-4">
            <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-teal-800 sm:h-14 sm:w-14"><FileText size={26} strokeWidth={1.8} /></span>
            <div>
              <p className="text-sm font-semibold text-teal-700">CareGuide Rural AI</p>
              <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">প্রেসক্রিপশন বুঝে নিন</h1>
              <p className="mt-2 text-base leading-7 text-slate-600">প্রেসক্রিপশনের ছবি দিন এবং ওষুধের তথ্য সহজ বাংলায় বুঝুন।</p>
            </div>
          </div>
        </header>

        <div className="mt-6 grid grid-cols-3 gap-2 text-xs font-semibold sm:gap-3 sm:text-sm" aria-label="কাজের ধাপ">
          {['ছবি দিন', 'তথ্য মিলিয়ে নিন', 'ব্যাখ্যা দেখুন'].map((step, index) => {
            const currentStep = explanation ? 3 : verifiedPayload ? 2 : hasReview ? 2 : 1
            const number = index + 1
            const active = number === currentStep
            const complete = number < currentStep
            return <span key={step} className={`flex min-h-12 items-center gap-2 rounded-xl px-2.5 py-2 ring-1 ring-inset sm:gap-3 sm:px-3 ${active ? 'bg-teal-50 text-teal-900 ring-teal-200' : complete ? 'bg-emerald-50 text-emerald-800 ring-emerald-100' : 'bg-white text-slate-500 ring-slate-200'}`}><span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full ${active ? 'bg-teal-700 text-white' : complete ? 'bg-emerald-700 text-white' : 'bg-slate-100 text-slate-600'}`}>{complete ? <Check size={14} /> : number}</span><span>{step}</span></span>
          })}
        </div>

        {error && <div role="alert" className="mt-5 flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 leading-6 text-red-800"><CircleAlert size={19} className="mt-0.5 shrink-0" />{error}</div>}

        {!hasReview && <section className="mt-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
          <div className="flex items-start gap-3">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-teal-800"><UploadCloud size={23} /></span>
            <div>
              <h2 className="text-lg font-bold text-slate-900 sm:text-xl">প্রেসক্রিপশনের ছবি আপলোড করুন</h2>
              <p className="mt-1 text-sm leading-6 text-slate-600">মোবাইল থেকে ছবি তুলুন অথবা গ্যালারি থেকে নির্বাচন করুন।</p>
            </div>
          </div>
          {!preview && <div className="mt-5 rounded-xl border-2 border-dashed border-teal-200 bg-teal-50/50 px-4 py-7 text-center sm:px-6 sm:py-10">
            <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-white text-teal-700 shadow-sm"><FileImage size={27} /></span>
            <p className="mt-4 font-semibold text-slate-800">ছবিটি পরিষ্কার ও সোজা করে তুলুন</p>
            <p className="mt-1 text-sm text-slate-600">লেখা যেন আলোতে স্পষ্ট দেখা যায়</p>
            <div className="mt-5 flex flex-col justify-center gap-3 sm:flex-row">
              <button type="button" onClick={() => cameraInputRef.current?.click()} className={buttonClass}><Camera size={19} /> ছবি তুলুন</button>
              <button type="button" onClick={() => galleryInputRef.current?.click()} className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-5 py-3 font-semibold text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-4 focus:ring-teal-100"><ImagePlus size={19} /> গ্যালারি থেকে নিন</button>
            </div>
            <p className="mt-5 text-xs font-medium text-slate-500">JPG, JPEG বা PNG · সর্বোচ্চ ১০ MB</p>
          </div>}
          <input ref={cameraInputRef} className="sr-only" type="file" accept="image/jpeg,image/png,.jpg,.jpeg,.png" capture="environment" aria-label="ক্যামেরা দিয়ে প্রেসক্রিপশনের ছবি তুলুন" onChange={(event) => { chooseFile(event.target.files?.[0]); event.target.value = '' }} />
          <input ref={galleryInputRef} className="sr-only" type="file" accept="image/jpeg,image/png,.jpg,.jpeg,.png" aria-label="গ্যালারি থেকে প্রেসক্রিপশনের ছবি বাছুন" onChange={(event) => { chooseFile(event.target.files?.[0]); event.target.value = '' }} />
          {preview && <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-3 sm:p-4">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
              <img src={preview} alt="নির্বাচিত প্রেসক্রিপশন" className="h-48 w-full rounded-lg bg-white object-contain sm:h-40 sm:w-40" />
              <div className="min-w-0 flex-1"><p className="font-semibold text-slate-900">ছবি প্রস্তুত</p><p className="mt-1 break-all text-sm text-slate-600">{file?.name}</p><p className="mt-1 text-sm text-slate-500">{(file.size / (1024 * 1024)).toFixed(2)} MB</p>
                <div className="mt-4 flex flex-col gap-2 sm:flex-row">
                  <button type="button" onClick={() => galleryInputRef.current?.click()} disabled={Boolean(busy)} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-60"><ImagePlus size={18} /> ছবি বদলান</button>
                  <button type="button" onClick={reset} disabled={Boolean(busy)} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 py-2 font-semibold text-slate-600 hover:bg-white disabled:opacity-60"><Trash2 size={17} /> সরিয়ে দিন</button>
                </div>
              </div>
              <button type="button" onClick={upload} disabled={Boolean(busy)} className={`${buttonClass} w-full shrink-0 sm:w-auto`}>{busy === 'upload' ? <><LoaderCircle className="animate-spin" size={19} /> লেখা পড়া হচ্ছে…</> : <>তথ্য দেখুন <ArrowRight size={18} /></>}</button>
            </div>
          </div>}
        </section>}

        {hasReview && <>
          {preview && <section className="mt-5 flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-3 shadow-sm sm:flex-row sm:items-center sm:p-4">
            <img src={preview} alt="আপলোড করা প্রেসক্রিপশন" className="h-28 w-full rounded-lg bg-slate-50 object-contain sm:h-20 sm:w-24" />
            <div className="min-w-0 flex-1"><p className="font-semibold text-slate-900">মূল প্রেসক্রিপশন</p><p className="truncate text-sm text-slate-500">{file?.name}</p></div>
            <button type="button" onClick={reset} disabled={Boolean(busy)} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60"><ImagePlus size={17} /> ছবি বদলান</button>
          </section>}
          <section className="mt-5 rounded-2xl border border-amber-200 bg-amber-50 p-4 sm:p-5" role="note">
            <h2 className="font-bold text-amber-950">তথ্য যাচাই করা হয়নি</h2>
            <p className="mt-1 leading-6 text-amber-900">ছবি থেকে পড়ায় ভুল হতে পারে। নিচের প্রতিটি তথ্য মূল প্রেসক্রিপশনের সঙ্গে মিলিয়ে দেখুন। অস্পষ্ট লেখা অনুমান করবেন না; চিকিৎসক বা ফার্মাসিস্টকে জিজ্ঞাসা করুন।</p>
          </section>

          {ocr.prescription_text && <section className="mt-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
            <div className="flex items-center gap-3"><span className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-100 text-slate-700"><FileText size={19} /></span><h2 className="font-bold text-slate-900">ছবি থেকে পড়া লেখা</h2></div>
            <pre className="mt-4 whitespace-pre-wrap break-words rounded-xl bg-slate-50 p-4 font-sans text-base leading-7 text-slate-800">{ocr.prescription_text}</pre>
          </section>}

          {(globalUncertainty.length > 0 || (ocr.unreadable_text ?? []).length > 0) && <section className="mt-5 rounded-2xl border border-orange-200 bg-orange-50 p-5" aria-labelledby="unclear-prescription-title">
            <div className="flex items-start gap-3"><span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white text-orange-700"><CircleAlert size={19} /></span><div><h2 id="unclear-prescription-title" className="font-bold text-orange-950">যে লেখা স্পষ্ট নয়</h2><p className="mt-1 text-sm leading-6 text-orange-900">এগুলো অনুমান করা হয়নি। মূল প্রেসক্রিপশন দেখে নিশ্চিত হোন।</p></div></div>
            {globalUncertainty.length > 0 && <p className="mt-3 text-sm font-semibold text-orange-900">{globalUncertainty.map((field) => FIELD_LABELS[field] ?? field).join('، ')}</p>}
            {(ocr.unreadable_text ?? []).map((text, index) => <p key={`${text}-${index}`} className="mt-2 rounded-lg bg-white/70 p-3 text-sm leading-6 text-orange-950">{text}</p>)}
          </section>}

          <section className="mt-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
            <div className="flex items-center gap-3"><span className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-50 text-teal-800"><FileImage size={19} /></span><div><h2 className="text-lg font-bold text-slate-900 sm:text-xl">ওষুধের তথ্য মিলিয়ে নিন</h2><p className="text-sm text-slate-600">প্রয়োজনে তথ্য ঠিক করুন বা যোগ করুন।</p></div></div>
            {medicines.length === 0 && <p className="mt-3 text-slate-600">কোনো ওষুধের তথ্য পড়া যায়নি। মূল প্রেসক্রিপশন দেখে নিচে তথ্য যোগ করতে পারেন।</p>}
            <div className="mt-4 space-y-5">
              {medicines.map((medicine, index) => <div key={index} className="rounded-xl border border-slate-200 p-4 sm:p-5">
                <div className="flex items-center justify-between gap-3"><h3 className="font-bold text-slate-900">ওষুধ {index + 1}</h3><button type="button" onClick={() => { setMedicines((current) => current.filter((_, i) => i !== index)); setVerifiedPayload(null); setExplanation(null) }} className="inline-flex min-h-10 items-center gap-1 rounded-lg px-3 text-sm font-medium text-red-700 hover:bg-red-50"><Trash2 size={16} /> বাদ দিন</button></div>
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  {MEDICINE_FIELDS.map(([field, label]) => <label key={field} className="text-sm font-semibold text-slate-700"><span className="flex flex-wrap items-center gap-2">{label}{medicine.uncertain_fields.includes(field) && <span className="rounded-full bg-orange-100 px-2 py-0.5 text-xs font-medium text-orange-800">স্পষ্ট নয়</span>}</span><input className={`${fieldClass} text-base`} value={medicine[field]} placeholder={medicine.uncertain_fields.includes(field) ? 'মূল প্রেসক্রিপশন দেখে লিখুন' : 'ছবিতে পাওয়া যায়নি'} onChange={(event) => updateMedicine(index, field, event.target.value)} /></label>)}
                </div>
              </div>)}
            </div>
            <button type="button" onClick={() => { setMedicines((current) => [...current, { medicine_name: '', strength: '', instructions: '', duration: '', uncertain_fields: [] }]); setVerifiedPayload(null); setExplanation(null) }} className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-lg border border-teal-700 px-4 py-2 font-semibold text-teal-800 hover:bg-teal-50"><Plus size={18} /> ওষুধ যোগ করুন</button>

            <div className="mt-6 border-t border-slate-200 pt-5">
              <h3 className="font-bold">অন্যান্য নির্দেশনা</h3>
              {otherInstructions.map((instruction, index) => <div key={index} className="mt-3 flex gap-2"><input aria-label={`অন্যান্য নির্দেশনা ${index + 1}`} className={fieldClass + ' mt-0'} value={instruction} onChange={(event) => { setOtherInstructions((current) => current.map((item, i) => i === index ? event.target.value : item)); setVerifiedPayload(null); setExplanation(null) }} /><button type="button" aria-label="নির্দেশনা বাদ দিন" onClick={() => { setOtherInstructions((current) => current.filter((_, i) => i !== index)); setVerifiedPayload(null); setExplanation(null) }} className="rounded-lg px-3 text-red-700 hover:bg-red-50"><Trash2 size={18} /></button></div>)}
              <button type="button" onClick={() => { setOtherInstructions((current) => [...current, '']); setVerifiedPayload(null); setExplanation(null) }} className="mt-3 inline-flex min-h-10 items-center gap-2 rounded-lg border border-slate-300 px-3 font-medium text-slate-700 hover:bg-slate-50"><Plus size={17} /> নির্দেশনা যোগ করুন</button>
            </div>
          </section>

          {!explanation && <section className="mt-5 rounded-2xl border border-teal-100 bg-white p-5 shadow-sm sm:p-6">
            <div className="flex items-start gap-3"><span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-teal-50 text-teal-800"><ShieldCheck size={21} /></span><div><h2 className="font-bold text-slate-900">আপনার সম্মতি</h2><label className="mt-2 flex cursor-pointer items-start gap-3 text-sm leading-6 text-slate-700"><input type="checkbox" checked={confirmed} onChange={(event) => { setConfirmed(event.target.checked); setVerifiedPayload(null) }} className="mt-1 h-5 w-5 shrink-0 accent-teal-700" /><span>আমি মূল প্রেসক্রিপশনের সঙ্গে তথ্য মিলিয়েছি। অস্পষ্ট তথ্য অনুমান করিনি এবং ব্যাখ্যা চাইতে নিশ্চিত করছি।</span></label></div></div>
            <div className="mt-5 flex flex-col gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:items-center sm:justify-between">
              <button type="button" onClick={reset} disabled={Boolean(busy)} className="min-h-12 rounded-lg border border-slate-300 px-5 py-3 font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60">ছবি বদলান</button>
              {!verifiedPayload ? <button type="button" onClick={verify} disabled={!confirmed || medicines.length === 0 || Boolean(busy)} className={buttonClass}>{busy === 'verify' ? <><LoaderCircle size={19} className="animate-spin" /> তথ্য যাচাই হচ্ছে…</> : <>তথ্য নিশ্চিত করুন <ArrowRight size={18} /></>}</button> : <div className="flex flex-col gap-3 sm:flex-row sm:items-center"><p role="status" className="inline-flex items-center gap-2 text-sm font-medium text-emerald-800"><CheckCircle2 size={18} /> তথ্য নিশ্চিত হয়েছে</p><button type="button" onClick={explain} disabled={Boolean(busy)} className={buttonClass}>{busy === 'explain' ? <><LoaderCircle size={19} className="animate-spin" /> ব্যাখ্যা তৈরি হচ্ছে…</> : <>বাংলা ব্যাখ্যা দেখুন <ArrowRight size={18} /></>}</button></div>}
            </div>
          </section>}

          {explanation && <section className="mt-5 overflow-hidden rounded-2xl border border-emerald-200 bg-white shadow-sm">
            <div className="flex items-start gap-3 border-b border-emerald-100 bg-emerald-50/70 p-5 sm:p-6"><span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-white text-emerald-700"><CheckCircle2 size={22} /></span><div><h2 className="text-lg font-bold text-emerald-950 sm:text-xl">প্রেসক্রিপশনের সহজ বাংলা ব্যাখ্যা</h2><p className="mt-1 text-sm text-emerald-900">আপনার নিশ্চিত করা তথ্যের ভিত্তিতে</p></div></div>
            <div className="p-5 sm:p-6">
              <p className="whitespace-pre-wrap text-base leading-8 text-slate-800">{explanation.explanation_bangla}</p>
              {explanation.medicine_explanations?.length > 0 && <div className="mt-6 space-y-3"><h3 className="font-bold text-slate-900">প্রতিটি ওষুধ সম্পর্কে</h3>{explanation.medicine_explanations.map((text, index) => <article key={index} className="rounded-xl border border-emerald-100 bg-emerald-50/50 p-4 sm:p-5"><h4 className="font-semibold text-emerald-950">ওষুধ {index + 1}</h4><p className="mt-2 whitespace-pre-wrap text-base leading-7 text-slate-800">{text}</p></article>)}</div>}
              {otherInstructions.some((item) => item.trim()) && <div className="mt-5 rounded-xl bg-slate-50 p-4"><h3 className="font-bold text-slate-900">প্রেসক্রিপশনের অন্যান্য নির্দেশনা</h3><ul className="mt-2 list-inside list-disc space-y-1 text-base leading-7 text-slate-700">{otherInstructions.filter((item) => item.trim()).map((item, index) => <li key={index}>{item}</li>)}</ul></div>}
              <div className="mt-5 flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-950"><ShieldCheck size={19} className="mt-0.5 shrink-0" /><p>কোনো তথ্য অস্পষ্ট হলে চিকিৎসক বা ফার্মাসিস্টের সঙ্গে কথা বলুন। এটি রোগ নির্ণয় বা চিকিৎসার পরামর্শ নয়; ওষুধের মাত্রা বা নির্দেশনা পরিবর্তন করবেন না।</p></div>
              <button type="button" onClick={reset} className="mt-5 inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-lg border border-teal-700 px-5 py-3 font-semibold text-teal-800 hover:bg-teal-50 sm:w-auto"><Plus size={18} /> নতুন প্রেসক্রিপশন বুঝুন</button>
            </div>
          </section>}
        </>}
        <p className="mt-6 flex items-start gap-2 text-sm leading-6 text-slate-500"><ShieldCheck size={17} className="mt-0.5 shrink-0" />এটি রোগ নির্ণয় বা চিকিৎসার পরামর্শ নয়। ওষুধের মাত্রা বা নির্দেশনা পরিবর্তন করবেন না।</p>
      </div>
    </DashboardLayout>
  )
}

export default PrescriptionExplanation
