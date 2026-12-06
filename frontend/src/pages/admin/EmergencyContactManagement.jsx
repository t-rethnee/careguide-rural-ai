import { useEffect, useState } from "react";
import { MapPin, Phone, Plus, Save, Search, X } from "lucide-react";

import api from "../../services/api";
import AdminSidebar from "../../components/admin/AdminSidebar";
import AdminHeader from "../../components/admin/AdminHeader";

const blankForm = {
  facility_id: "",
  contact_name: "",
  contact_number: "",
  contact_type: "",
  source_name: "",
  source_url: "",
};

const facilityName = (facility) => facility?.name_bangla || facility?.name || "প্রতিষ্ঠানের তথ্য নেই";

const EmergencyContactManagement = () => {
  const [contacts, setContacts] = useState([]);
  const [facilities, setFacilities] = useState([]);
  const [selectedContact, setSelectedContact] = useState(null);
  const [form, setForm] = useState(blankForm);
  const [contactSearch, setContactSearch] = useState("");
  const [facilitySearch, setFacilitySearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [facilityLoading, setFacilityLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;
    Promise.allSettled([
      api.get("/api/admin/emergency-contacts/", { params: { limit: 200 } }),
      api.get("/api/admin/facilities/", { params: { limit: 200 } }),
    ]).then(([contactResult, facilityResult]) => {
      if (!active) return;
      if (contactResult.status === "fulfilled") {
        setContacts(contactResult.value.data.contacts || []);
      } else {
        setError("জরুরি যোগাযোগের তালিকা আনা যায়নি। আবার চেষ্টা করুন।");
      }
      if (facilityResult.status === "fulfilled") {
        setFacilities(facilityResult.value.data.facilities || []);
      } else {
        setError("প্রতিষ্ঠানের তালিকা আনা যায়নি। যোগাযোগ যোগ করতে তালিকাটি খুঁজুন।");
      }
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, []);

  const loadContacts = async (search = "") => {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get("/api/admin/emergency-contacts/", {
        params: { search: search.trim() || undefined, limit: 200 },
      });
      setContacts(data.contacts || []);
    } catch {
      setError("জরুরি যোগাযোগের তালিকা আনা যায়নি। আবার চেষ্টা করুন।");
    } finally {
      setLoading(false);
    }
  };

  const loadFacilities = async () => {
    setFacilityLoading(true);
    setError("");
    try {
      const { data } = await api.get("/api/admin/facilities/", {
        params: { search: facilitySearch.trim() || undefined, limit: 200 },
      });
      setFacilities(data.facilities || []);
      if (!data.facilities?.length) setError("এই খোঁজে কোনো প্রতিষ্ঠান পাওয়া যায়নি।");
    } catch {
      setError("প্রতিষ্ঠানের তালিকা আনা যায়নি। আবার চেষ্টা করুন।");
    } finally {
      setFacilityLoading(false);
    }
  };

  const startCreate = () => {
    setSelectedContact(null);
    setForm(blankForm);
    setError("");
    setMessage("");
  };

  const startEdit = (contact) => {
    setSelectedContact(contact);
    setForm({
      facility_id: String(contact.facility_id),
      contact_name: contact.contact_name || "",
      contact_number: contact.contact_number,
      contact_type: contact.contact_type,
      source_name: contact.source_name || "",
      source_url: contact.source_url || "",
    });
    setError("");
    setMessage("");
  };

  const cancelEdit = () => {
    setSelectedContact(null);
    setForm(blankForm);
    setError("");
    setMessage("");
  };

  const saveContact = async (event) => {
    event.preventDefault();
    setError("");
    setMessage("");
    if (!form.facility_id) {
      setError("সংশ্লিষ্ট প্রতিষ্ঠান নির্বাচন করুন।");
      return;
    }
    setSaving(true);
    const payload = {
      facility_id: Number(form.facility_id),
      contact_name: form.contact_name.trim() || null,
      contact_number: form.contact_number.trim(),
      contact_type: form.contact_type.trim(),
      source_name: form.source_name.trim() || null,
      source_url: form.source_url.trim() || null,
    };
    try {
      const response = selectedContact
        ? await api.patch(`/api/admin/emergency-contacts/${selectedContact.id}`, payload)
        : await api.post("/api/admin/emergency-contacts/", payload);
      const savedContact = response.data;
      setContacts((current) => {
        const exists = current.some((contact) => contact.id === savedContact.id);
        return exists
          ? current.map((contact) => contact.id === savedContact.id ? savedContact : contact)
          : [savedContact, ...current];
      });
      setSelectedContact(savedContact);
      setForm({
        facility_id: String(savedContact.facility_id),
        contact_name: savedContact.contact_name || "",
        contact_number: savedContact.contact_number,
        contact_type: savedContact.contact_type,
        source_name: savedContact.source_name || "",
        source_url: savedContact.source_url || "",
      });
      setMessage(selectedContact?.is_verified
        ? "তথ্য বদলেছে। নম্বরটি আবার যাচাই না করা পর্যন্ত এটি ব্যবহারকারীদের দেখানো হবে না।"
        : selectedContact ? "জরুরি যোগাযোগের তথ্য সংরক্ষণ হয়েছে।" : "যোগাযোগ যোগ হয়েছে; যাচাই না হওয়া পর্যন্ত এটি ব্যবহারকারীদের দেখানো হবে না।");
    } catch (requestError) {
      setError(requestError.response?.status === 422
        ? "নাম, ফোন নম্বর, যোগাযোগের ধরন ও প্রতিষ্ঠানের তথ্য যাচাই করুন।"
        : requestError.response?.status === 404
          ? "সংশ্লিষ্ট প্রতিষ্ঠান বা যোগাযোগটি পাওয়া যায়নি। তালিকা আবার দেখুন।"
          : "তথ্য সংরক্ষণ করা যায়নি। আবার চেষ্টা করুন।");
    } finally {
      setSaving(false);
    }
  };

  const setVerification = async (contact) => {
    setError("");
    setMessage("");
    try {
      const { data } = await api.patch(
        `/api/admin/emergency-contacts/${contact.id}/verification`,
        { is_verified: !contact.is_verified },
      );
      setContacts((current) => current.map((item) => item.id === data.id ? data : item));
      if (selectedContact?.id === data.id) setSelectedContact(data);
      setMessage(data.is_verified
        ? "যোগাযোগটি যাচাই করা হয়েছে এবং ব্যবহারকারীদের দেখানো হবে।"
        : "যাচাইকরণ বাতিল হয়েছে; যোগাযোগটি ব্যবহারকারীদের দেখানো হবে না।");
    } catch {
      setError("যাচাইকরণের অবস্থা সংরক্ষণ করা যায়নি। আবার চেষ্টা করুন।");
    }
  };

  return (
    <div className="flex min-h-screen bg-slate-50">
      <AdminSidebar />
      <main className="min-w-0 flex-1">
        <AdminHeader title="জরুরি যোগাযোগ ব্যবস্থাপনা" />
        <div className="mx-auto w-full max-w-6xl p-4 sm:p-6 lg:p-8">
          <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <h2 className="text-xl font-bold text-slate-900">জরুরি যোগাযোগ</h2>
              <p className="mt-1 text-sm leading-6 text-slate-600">যোগাযোগ যোগ বা সম্পাদনা করুন। ব্যবহারকারীদের দেখাতে আলাদাভাবে যাচাই করুন।</p>
            </div>
            <button type="button" onClick={startCreate} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-emerald-700 px-4 text-sm font-semibold text-white hover:bg-emerald-800">
              <Plus size={17} />নতুন যোগাযোগ যোগ করুন
            </button>
          </div>

          {message && <p role="status" className="mb-4 rounded-lg bg-emerald-50 p-3 text-sm leading-6 text-emerald-800">{message}</p>}
          {error && <p role="alert" className="mb-4 rounded-lg bg-red-50 p-3 text-sm leading-6 text-red-700">{error}</p>}

          <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
            <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
              <form onSubmit={(event) => { event.preventDefault(); loadContacts(contactSearch); }} className="flex gap-2 border-b border-slate-100 p-3">
                <label className="sr-only" htmlFor="emergency-contact-search">যোগাযোগ খুঁজুন</label>
                <input id="emergency-contact-search" value={contactSearch} onChange={(event) => setContactSearch(event.target.value)} placeholder="নাম, নম্বর বা প্রতিষ্ঠান দিয়ে খুঁজুন" className="min-h-10 min-w-0 flex-1 rounded-lg border border-slate-300 px-3 text-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100" />
                <button type="submit" className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-emerald-700 px-3 text-sm font-semibold text-white"><Search size={16} />খুঁজুন</button>
              </form>
              {loading ? (
                <p className="p-5 text-sm text-slate-500">তালিকা আনা হচ্ছে…</p>
              ) : contacts.length === 0 ? (
                <p className="p-5 text-sm leading-6 text-slate-500">এখনো কোনো জরুরি যোগাযোগ যোগ করা হয়নি।</p>
              ) : (
                <ul className="max-h-[40rem] divide-y divide-slate-100 overflow-y-auto">
                  {contacts.map((contact) => (
                    <li key={contact.id} className={`p-4 ${selectedContact?.id === contact.id ? "bg-emerald-50/60" : ""}`}>
                      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="font-semibold text-slate-900">{contact.contact_name || contact.contact_type}</p>
                            <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${contact.is_verified ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                              {contact.is_verified ? "যাচাইকৃত" : "যাচাই হয়নি"}
                            </span>
                          </div>
                          <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-700"><Phone size={15} />{contact.contact_number}</p>
                          <p className="mt-1 text-sm text-slate-600">ধরন: {contact.contact_type}</p>
                          <p className="mt-1 flex items-start gap-1.5 text-xs leading-5 text-slate-500"><MapPin size={14} className="mt-0.5 shrink-0" />{facilityName(contact.facility)}</p>
                        </div>
                        <div className="flex shrink-0 gap-2">
                          <button type="button" onClick={() => startEdit(contact)} className="min-h-9 rounded-md border border-slate-300 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-50">সম্পাদনা</button>
                          <button type="button" onClick={() => setVerification(contact)} className={`min-h-9 rounded-md px-3 text-xs font-semibold ${contact.is_verified ? "border border-amber-300 text-amber-800 hover:bg-amber-50" : "bg-emerald-700 text-white hover:bg-emerald-800"}`}>
                            {contact.is_verified ? "যাচাই বাতিল" : "যাচাই করুন"}
                          </button>
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
              <div className="mb-4 border-b border-slate-100 pb-4">
                <h3 className="font-bold text-slate-900">{selectedContact ? "যোগাযোগ সম্পাদনা" : "নতুন যোগাযোগ"}</h3>
                <p className="mt-1 text-xs leading-5 text-slate-500">যোগাযোগ যোগ করলে সেটি যাচাই না হওয়া পর্যন্ত সাধারণ ব্যবহারকারীদের কাছে প্রকাশ হবে না।</p>
              </div>
              <form onSubmit={saveContact} className="space-y-3.5">
                <div>
                  <label htmlFor="facility-search" className="mb-1.5 block text-sm font-medium text-slate-700">প্রতিষ্ঠান খুঁজুন</label>
                  <div className="flex gap-2">
                    <input id="facility-search" value={facilitySearch} onChange={(event) => setFacilitySearch(event.target.value)} placeholder="প্রতিষ্ঠানের নাম বা এলাকা" className="min-h-10 min-w-0 flex-1 rounded-lg border border-slate-300 px-3 text-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100" />
                    <button type="button" onClick={loadFacilities} disabled={facilityLoading} className="min-h-10 rounded-lg border border-slate-300 px-3 text-sm font-semibold text-slate-700 disabled:opacity-50">{facilityLoading ? "খুঁজছে…" : "খুঁজুন"}</button>
                  </div>
                </div>
                <div>
                  <label htmlFor="emergency-facility" className="mb-1.5 block text-sm font-medium text-slate-700">সংশ্লিষ্ট প্রতিষ্ঠান</label>
                  <select id="emergency-facility" required value={form.facility_id} onChange={(event) => setForm((current) => ({ ...current, facility_id: event.target.value }))} className="min-h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100">
                    <option value="">প্রতিষ্ঠান নির্বাচন করুন</option>
                    {facilities.map((facility) => <option key={facility.id} value={facility.id}>{facilityName(facility)} — {facility.upazila}, {facility.district}</option>)}
                  </select>
                </div>
                <div>
                  <label htmlFor="contact-name" className="mb-1.5 block text-sm font-medium text-slate-700">যোগাযোগের নাম (ঐচ্ছিক)</label>
                  <input id="contact-name" value={form.contact_name} onChange={(event) => setForm((current) => ({ ...current, contact_name: event.target.value }))} maxLength={150} className="min-h-11 w-full rounded-lg border border-slate-300 px-3 text-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100" />
                </div>
                <div>
                  <label htmlFor="contact-type" className="mb-1.5 block text-sm font-medium text-slate-700">যোগাযোগের ধরন</label>
                  <input id="contact-type" required value={form.contact_type} onChange={(event) => setForm((current) => ({ ...current, contact_type: event.target.value }))} maxLength={100} placeholder="যেমন: জরুরি বিভাগ বা অ্যাম্বুলেন্স" className="min-h-11 w-full rounded-lg border border-slate-300 px-3 text-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100" />
                </div>
                <div>
                  <label htmlFor="contact-number" className="mb-1.5 block text-sm font-medium text-slate-700">ফোন নম্বর</label>
                  <input id="contact-number" required type="tel" value={form.contact_number} onChange={(event) => setForm((current) => ({ ...current, contact_number: event.target.value }))} maxLength={30} className="min-h-11 w-full rounded-lg border border-slate-300 px-3 text-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100" />
                </div>
                <div>
                  <label htmlFor="source-name" className="mb-1.5 block text-sm font-medium text-slate-700">তথ্যের উৎস (ঐচ্ছিক)</label>
                  <input id="source-name" value={form.source_name} onChange={(event) => setForm((current) => ({ ...current, source_name: event.target.value }))} maxLength={255} placeholder="যে সূত্র থেকে নম্বরটি যাচাই করেছেন" className="min-h-11 w-full rounded-lg border border-slate-300 px-3 text-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100" />
                  <input aria-label="তথ্যের উৎসের লিংক (ঐচ্ছিক)" value={form.source_url} onChange={(event) => setForm((current) => ({ ...current, source_url: event.target.value }))} maxLength={2000} placeholder="উৎসের লিংক (ঐচ্ছিক)" className="mt-2 min-h-11 w-full rounded-lg border border-slate-300 px-3 text-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100" />
                </div>
                <div className="flex flex-col-reverse gap-2 border-t border-slate-100 pt-4 sm:flex-row sm:justify-end">
                  <button type="button" onClick={cancelEdit} disabled={saving} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"><X size={16} />বাতিল</button>
                  <button type="submit" disabled={saving || !facilities.length} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-emerald-700 px-4 text-sm font-semibold text-white hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-60"><Save size={16} />{saving ? "সংরক্ষণ হচ্ছে…" : "তথ্য সংরক্ষণ করুন"}</button>
                </div>
              </form>
            </section>
          </div>
        </div>
      </main>
    </div>
  );
};

export default EmergencyContactManagement;
