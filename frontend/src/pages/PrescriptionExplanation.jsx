import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, CheckCircle2, FileImage, LoaderCircle, Plus, Trash2, UploadCloud } from 'lucide-react'
import Navbar from '../components/Navbar'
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
    <div className="min-h-screen bg-slate-50 text-slate-800">
      <Navbar />
      <main className="mx-auto max-w-4xl px-4 py-7 sm:px-6 sm:py-10">
        <Link to="/dashboard" className="inline-flex items-center gap-2 py-2 font-medium text-teal-800 hover:underline"><ArrowLeft size={18} /> ড্যাশবোর্ডে ফিরুন</Link>
        <header className="mt-4">
          <p className="text-sm font-semibold text-teal-700">CareGuide Rural AI</p>
          <h1 className="mt-1 text-2xl font-bold sm:text-3xl">প্রেসক্রিপশন ব্যাখ্যা</h1>
          <p className="mt-3 leading-7 text-slate-600">ছবি থেকে লেখা পড়ে নিন, মূল প্রেসক্রিপশনের সঙ্গে মিলিয়ে নিশ্চিত করুন, তারপর সহজ বাংলায় ব্যাখ্যা দেখুন।</p>
        </header>

        <div className="mt-6 flex flex-wrap gap-2 text-sm font-medium" aria-label="কাজের ধাপ">
          {['১. ছবি দিন', '২. তথ্য মিলিয়ে নিন', '৩. ব্যাখ্যা দেখুন'].map((step) => <span key={step} className="rounded-full bg-white px-4 py-2 text-teal-800 ring-1 ring-slate-200">{step}</span>)}
        </div>

        {error && <div role="alert" className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-red-800">{error}</div>}

        {!hasReview && <section className="mt-6 rounded-xl border border-slate-200 bg-white p-5 sm:p-7">
          <h2 className="text-xl font-bold">প্রেসক্রিপশনের ছবি দিন</h2>
          <p className="mt-2 leading-6 text-slate-600">পরিষ্কার আলোতে তোলা JPG, JPEG বা PNG ছবি দিন। সর্বোচ্চ ১০ মেগাবাইট।</p>
          <label className="mt-5 flex min-h-36 cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-teal-300 bg-teal-50 p-5 text-center hover:bg-teal-100">
            <UploadCloud size={30} className="text-teal-700" />
            <span className="mt-2 font-semibold text-teal-900">ছবি নির্বাচন করুন</span>
            <input className="sr-only" type="file" accept="image/jpeg,image/png,.jpg,.jpeg,.png" onChange={(event) => { chooseFile(event.target.files?.[0]); event.target.value = '' }} />
          </label>
          {preview && <div className="mt-5 flex flex-wrap items-center gap-3">
            <div className="flex min-w-0 items-center gap-3 rounded-lg bg-slate-50 p-3"><img src={preview} alt="নির্বাচিত প্রেসক্রিপশন" className="h-20 w-20 rounded-md object-cover" /><div className="min-w-0"><p className="truncate font-medium">{file?.name}</p><p className="text-sm text-slate-500">{(file.size / (1024 * 1024)).toFixed(2)} MB</p></div></div>
            <button type="button" onClick={reset} disabled={Boolean(busy)} className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg border border-slate-300 px-4 py-3 font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60"><Trash2 size={18} /> ছবি সরান</button>
            <button type="button" onClick={upload} disabled={Boolean(busy)} className={buttonClass}>{busy === 'upload' ? <><LoaderCircle className="animate-spin" size={19} /> লেখা পড়া হচ্ছে…</> : <><FileImage size={19} /> প্রেসক্রিপশন আপলোড করুন</>}</button>
          </div>}
        </section>}

        {hasReview && <>
          <section className="mt-6 rounded-xl border border-amber-300 bg-amber-50 p-4 sm:p-5" role="note">
            <h2 className="font-bold text-amber-950">তথ্য যাচাই করা হয়নি</h2>
            <p className="mt-1 leading-6 text-amber-900">ছবি থেকে পড়ায় ভুল হতে পারে। নিচের প্রতিটি তথ্য মূল প্রেসক্রিপশনের সঙ্গে মিলিয়ে দেখুন। অস্পষ্ট লেখা অনুমান করবেন না; চিকিৎসক বা ফার্মাসিস্টকে জিজ্ঞাসা করুন।</p>
          </section>

          {ocr.prescription_text && <section className="mt-5 rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="font-bold">ছবি থেকে পড়া সম্পূর্ণ লেখা</h2>
            <pre className="mt-3 whitespace-pre-wrap break-words rounded-lg bg-slate-50 p-4 font-sans leading-7 text-slate-700">{ocr.prescription_text}</pre>
          </section>}

          {(globalUncertainty.length > 0 || (ocr.unreadable_text ?? []).length > 0) && <section className="mt-5 rounded-xl border border-orange-200 bg-orange-50 p-5">
            <h2 className="font-bold text-orange-950">অস্পষ্ট বা অনিশ্চিত লেখা</h2>
            {globalUncertainty.length > 0 && <p className="mt-2 text-orange-900">{globalUncertainty.map((field) => FIELD_LABELS[field] ?? field).join('، ')}</p>}
            {(ocr.unreadable_text ?? []).map((text, index) => <p key={`${text}-${index}`} className="mt-2 text-orange-900">• {text}</p>)}
          </section>}

          <section className="mt-5 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
            <h2 className="text-xl font-bold">ওষুধের তথ্য মিলিয়ে নিন</h2>
            {medicines.length === 0 && <p className="mt-3 text-slate-600">কোনো ওষুধের তথ্য পড়া যায়নি। মূল প্রেসক্রিপশন দেখে নিচে তথ্য যোগ করতে পারেন।</p>}
            <div className="mt-4 space-y-5">
              {medicines.map((medicine, index) => <div key={index} className="rounded-xl border border-slate-200 p-4">
                <div className="flex items-center justify-between gap-3"><h3 className="font-bold">ওষুধ {index + 1}</h3><button type="button" onClick={() => { setMedicines((current) => current.filter((_, i) => i !== index)); setVerifiedPayload(null); setExplanation(null) }} className="inline-flex items-center gap-1 rounded px-2 py-1 text-sm text-red-700 hover:bg-red-50"><Trash2 size={16} /> বাদ দিন</button></div>
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  {MEDICINE_FIELDS.map(([field, label]) => <label key={field} className="text-sm font-medium text-slate-700">{label}{medicine.uncertain_fields.includes(field) && <span className="ml-2 text-orange-700">— অস্পষ্ট</span>}<input className={fieldClass} value={medicine[field]} placeholder={medicine.uncertain_fields.includes(field) ? 'মূল প্রেসক্রিপশন দেখে লিখুন; অনুমান করবেন না' : 'ছবি থেকে পাওয়া যায়নি'} onChange={(event) => updateMedicine(index, field, event.target.value)} /></label>)}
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

          {!explanation && <section className="mt-5 rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
            <label className="flex cursor-pointer items-start gap-3 leading-6"><input type="checkbox" checked={confirmed} onChange={(event) => { setConfirmed(event.target.checked); setVerifiedPayload(null) }} className="mt-1 h-5 w-5 accent-teal-700" /><span>আমি মূল প্রেসক্রিপশনের সঙ্গে তথ্য মিলিয়ে দেখেছি। অস্পষ্ট তথ্য অনুমান করিনি এবং ব্যাখ্যা চাইতে নিশ্চিত করছি।</span></label>
            <div className="mt-5 flex flex-col gap-3 sm:flex-row">
              <button type="button" onClick={reset} className="min-h-12 rounded-lg border border-slate-300 px-5 py-3 font-semibold text-slate-700 hover:bg-slate-50">অন্য ছবি দিন</button>
              {!verifiedPayload ? <button type="button" onClick={verify} disabled={!confirmed || medicines.length === 0 || Boolean(busy)} className={buttonClass}>{busy === 'verify' ? <><LoaderCircle size={19} className="animate-spin" /> যাচাই হচ্ছে…</> : 'তথ্য নিশ্চিত করুন'}</button> : <button type="button" onClick={explain} disabled={Boolean(busy)} className={buttonClass}>{busy === 'explain' ? <><LoaderCircle size={19} className="animate-spin" /> ব্যাখ্যা তৈরি হচ্ছে…</> : 'ব্যাখ্যা দেখুন'}</button>}
            </div>
          </section>}

          {explanation && <section className="mt-6 rounded-xl border border-emerald-200 bg-white p-5 sm:p-7">
            <div className="flex items-center gap-2 text-emerald-800"><CheckCircle2 size={23} /><h2 className="text-xl font-bold">প্রেসক্রিপশনের সহজ বাংলা ব্যাখ্যা</h2></div>
            <p className="mt-4 whitespace-pre-wrap leading-8 text-slate-800">{explanation.explanation_bangla}</p>
            {explanation.medicine_explanations?.length > 0 && <div className="mt-6 space-y-3"><h3 className="font-bold">প্রতিটি ওষুধ সম্পর্কে</h3>{explanation.medicine_explanations.map((text, index) => <article key={index} className="rounded-lg bg-emerald-50 p-4"><h4 className="font-semibold text-emerald-950">ওষুধ {index + 1}</h4><p className="mt-2 whitespace-pre-wrap leading-7 text-slate-800">{text}</p></article>)}</div>}
            {otherInstructions.some((item) => item.trim()) && <div className="mt-5 rounded-lg bg-slate-50 p-4"><h3 className="font-bold">প্রেসক্রিপশনের অন্যান্য নির্দেশনা</h3><ul className="mt-2 list-inside list-disc space-y-1 leading-7">{otherInstructions.filter((item) => item.trim()).map((item, index) => <li key={index}>{item}</li>)}</ul></div>}
            <p className="mt-5 border-t border-slate-200 pt-4 text-sm leading-6 text-slate-600">এই ব্যাখ্যা শুধু প্রেসক্রিপশনে লেখা তথ্য বোঝাতে সাহায্য করে। কোনো তথ্য অস্পষ্ট হলে চিকিৎসক বা ফার্মাসিস্টের সঙ্গে কথা বলুন।</p>
            <button type="button" onClick={reset} className="mt-5 min-h-12 rounded-lg border border-teal-700 px-5 py-3 font-semibold text-teal-800 hover:bg-teal-50">নতুন প্রেসক্রিপশন ব্যাখ্যা করুন</button>
          </section>}
        </>}
        <footer className="mt-8 text-center text-sm leading-6 text-slate-500">এটি রোগ নির্ণয় বা চিকিৎসার পরামর্শ নয়। ওষুধের মাত্রা বা নির্দেশনা পরিবর্তন করবেন না।</footer>
      </main>
    </div>
  )
}

export default PrescriptionExplanation
