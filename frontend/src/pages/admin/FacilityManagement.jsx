import { useEffect, useState } from "react";
import { Mail, MapPin, Phone, Search, Save, X } from "lucide-react";

import api from "../../services/api";
import AdminSidebar from "../../components/admin/AdminSidebar";
import AdminHeader from "../../components/admin/AdminHeader";

const emptyForm = { address: "", contact_number: "", email: "" };
const PAGE_SIZE = 100;

const getFacilityLabel = (facility) =>
  facility.name_bangla || facility.name || "নাম পাওয়া যায়নি";

const FacilityManagement = () => {
  const [facilities, setFacilities] = useState([]);
  const [search, setSearch] = useState("");
  const [submittedSearch, setSubmittedSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [total, setTotal] = useState(0);
  const [selectedFacility, setSelectedFacility] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;
    api.get("/api/admin/facilities/", {
      params: { offset: 0, limit: 100 },
    })
      .then(({ data }) => {
        if (active) {
          setFacilities(data.facilities || []);
          setTotal(data.total || 0);
        }
      })
      .catch(() => {
        if (active) setError("প্রতিষ্ঠানের তালিকা আনা যায়নি। আবার চেষ্টা করুন।");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => { active = false; };
  }, []);

  const loadPage = async (nextOffset, query = submittedSearch) => {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get("/api/admin/facilities/", {
        params: { search: query || undefined, offset: nextOffset, limit: PAGE_SIZE },
      });
      setFacilities(data.facilities || []);
      setTotal(data.total || 0);
      setOffset(nextOffset);
    } catch {
      setError("প্রতিষ্ঠানের তালিকা আনা যায়নি। আবার চেষ্টা করুন।");
    } finally {
      setLoading(false);
    }
  };

  const searchFacilities = async (event) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");
    setSelectedFacility(null);
    setSubmittedSearch(search.trim());

    try {
      const { data } = await api.get("/api/admin/facilities/", {
        params: { search: search.trim() || undefined, offset: 0, limit: PAGE_SIZE },
      });
      setFacilities(data.facilities || []);
      setTotal(data.total || 0);
      setOffset(0);
    } catch {
      setError("প্রতিষ্ঠানের তালিকা আনা যায়নি। আবার চেষ্টা করুন।");
    } finally {
      setLoading(false);
    }
  };

  const selectFacility = (facility) => {
    setSelectedFacility(facility);
    setForm({
      address: facility.address || "",
      contact_number: facility.contact_number || "",
      email: facility.email || "",
    });
    setError("");
    setMessage("");
  };

  const cancelEdit = () => {
    setSelectedFacility(null);
    setForm(emptyForm);
    setError("");
    setMessage("");
  };

  const saveFacility = async (event) => {
    event.preventDefault();
    if (!selectedFacility) return;

    setSaving(true);
    setError("");
    setMessage("");
    try {
      const { data: updatedFacility } = await api.patch(
        `/api/admin/facilities/${selectedFacility.id}`,
        {
          address: form.address,
          contact_number: form.contact_number,
          email: form.email,
        },
      );
      setFacilities((current) => current.map((facility) => (
        facility.id === updatedFacility.id ? updatedFacility : facility
      )));
      setSelectedFacility(updatedFacility);
      setForm({
        address: updatedFacility.address || "",
        contact_number: updatedFacility.contact_number || "",
        email: updatedFacility.email || "",
      });
      setMessage("প্রতিষ্ঠানের যোগাযোগের তথ্য সংরক্ষণ হয়েছে।");
    } catch (requestError) {
      if (requestError.response?.status === 404) {
        setError("প্রতিষ্ঠানটি পাওয়া যায়নি। তালিকা আবার হালনাগাদ করুন।");
      } else if (requestError.response?.status === 422) {
        setError("ফোন নম্বর বা ইমেইল ঠিক আছে কি না দেখে আবার চেষ্টা করুন।");
      } else {
        setError("তথ্য সংরক্ষণ করা যায়নি। আবার চেষ্টা করুন।");
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex min-h-screen bg-slate-50">
      <AdminSidebar />
      <main className="min-w-0 flex-1">
        <AdminHeader title="প্রতিষ্ঠানের যোগাযোগের তথ্য" />
        <div className="mx-auto w-full max-w-6xl p-4 sm:p-6 lg:p-8">
          <section className="mb-5">
            <h2 className="text-xl font-bold text-slate-900">প্রতিষ্ঠানের তথ্য হালনাগাদ</h2>
            <p className="mt-1 text-sm leading-6 text-slate-600">
              তালিকা থেকে প্রতিষ্ঠান বেছে ঠিকানা, ফোন নম্বর বা ইমেইল সম্পাদনা করুন।
            </p>
          </section>

          {message && <p role="status" className="mb-4 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">{message}</p>}
          {error && <p role="alert" className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

          <form onSubmit={searchFacilities} className="mb-5 flex flex-col gap-2 rounded-xl border border-slate-200 bg-white p-3 shadow-sm sm:flex-row">
            <label className="sr-only" htmlFor="facility-search">প্রতিষ্ঠান খুঁজুন</label>
            <input
              id="facility-search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="নাম, ঠিকানা বা এলাকা দিয়ে খুঁজুন"
              className="min-h-11 min-w-0 flex-1 rounded-lg border border-slate-300 px-3 text-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100"
            />
            <button type="submit" className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-emerald-700 px-4 text-sm font-semibold text-white hover:bg-emerald-800">
              <Search size={17} />খুঁজুন
            </button>
          </form>

          <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
            <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm" aria-label="প্রতিষ্ঠানের তালিকা">
              <div className="border-b border-slate-100 px-4 py-3">
                <h3 className="font-semibold text-slate-800">প্রতিষ্ঠানের তালিকা</h3>
                <p className="mt-0.5 text-xs text-slate-500">
                  {submittedSearch ? `“${submittedSearch}” খোঁজের ফল` : "প্রতিষ্ঠানের তালিকা"}
                </p>
              </div>
              {loading ? (
                <p className="p-5 text-sm text-slate-500">তালিকা আনা হচ্ছে…</p>
              ) : facilities.length === 0 ? (
                <p className="p-5 text-sm text-slate-500">কোনো প্রতিষ্ঠান পাওয়া যায়নি।</p>
              ) : (
                <ul className="max-h-[32rem] divide-y divide-slate-100 overflow-y-auto">
                  {facilities.map((facility) => (
                    <li key={facility.id}>
                      <button
                        type="button"
                        onClick={() => selectFacility(facility)}
                        aria-pressed={selectedFacility?.id === facility.id}
                        className={`w-full px-4 py-3 text-left transition hover:bg-emerald-50 ${selectedFacility?.id === facility.id ? "bg-emerald-50 ring-1 ring-inset ring-emerald-200" : ""}`}
                      >
                        <span className="block font-semibold text-slate-900">{getFacilityLabel(facility)}</span>
                        {facility.name_bangla && facility.name && (
                          <span className="block text-xs text-slate-500">{facility.name}</span>
                        )}
                        <span className="mt-1 flex items-start gap-1.5 text-xs leading-5 text-slate-600">
                          <MapPin size={14} className="mt-0.5 shrink-0" />
                          {[facility.area_name, facility.upazila, facility.district].filter(Boolean).join(", ")}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              {!loading && total > PAGE_SIZE && (
                <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-xs text-slate-600">
                  <span>{offset + 1}–{Math.min(offset + facilities.length, total)} / {total}</span>
                  <div className="flex gap-2">
                    <button type="button" disabled={offset === 0} onClick={() => loadPage(Math.max(0, offset - PAGE_SIZE))} className="min-h-9 rounded-md border border-slate-300 px-3 disabled:opacity-50">আগের</button>
                    <button type="button" disabled={offset + PAGE_SIZE >= total} onClick={() => loadPage(offset + PAGE_SIZE)} className="min-h-9 rounded-md border border-slate-300 px-3 disabled:opacity-50">পরের</button>
                  </div>
                </div>
              )}
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5" aria-label="যোগাযোগের তথ্য সম্পাদনা">
              {!selectedFacility ? (
                <div className="flex min-h-48 items-center justify-center text-center text-sm text-slate-500">
                  সম্পাদনা করতে তালিকা থেকে একটি প্রতিষ্ঠান বেছে নিন।
                </div>
              ) : (
                <>
                  <div className="mb-5 border-b border-slate-100 pb-4">
                    <h3 className="font-bold text-slate-900">{getFacilityLabel(selectedFacility)}</h3>
                    <p className="mt-1 text-sm text-slate-500">ঠিকানা ও যোগাযোগের তথ্য সম্পাদনা করুন</p>
                  </div>
                  <form onSubmit={saveFacility} className="space-y-4">
                    <div>
                      <label htmlFor="facility-address" className="mb-1.5 block text-sm font-medium text-slate-700">ঠিকানা</label>
                      <textarea
                        id="facility-address"
                        value={form.address}
                        onChange={(event) => setForm((current) => ({ ...current, address: event.target.value }))}
                        maxLength={2000}
                        rows={3}
                        className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100"
                      />
                    </div>
                    <div>
                      <label htmlFor="facility-phone" className="mb-1.5 block text-sm font-medium text-slate-700">ফোন নম্বর</label>
                      <div className="relative">
                        <Phone size={17} className="pointer-events-none absolute left-3 top-3 text-slate-400" />
                        <input
                          id="facility-phone"
                          type="tel"
                          value={form.contact_number}
                          onChange={(event) => setForm((current) => ({ ...current, contact_number: event.target.value }))}
                          maxLength={30}
                          className="min-h-11 w-full rounded-lg border border-slate-300 py-2 pl-10 pr-3 text-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100"
                        />
                      </div>
                    </div>
                    <div>
                      <label htmlFor="facility-email" className="mb-1.5 block text-sm font-medium text-slate-700">ইমেইল</label>
                      <div className="relative">
                        <Mail size={17} className="pointer-events-none absolute left-3 top-3 text-slate-400" />
                        <input
                          id="facility-email"
                          type="email"
                          value={form.email}
                          onChange={(event) => setForm((current) => ({ ...current, email: event.target.value }))}
                          maxLength={255}
                          className="min-h-11 w-full rounded-lg border border-slate-300 py-2 pl-10 pr-3 text-sm outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100"
                        />
                      </div>
                    </div>
                    <div className="flex flex-col-reverse gap-2 border-t border-slate-100 pt-4 sm:flex-row sm:justify-end">
                      <button type="button" onClick={cancelEdit} disabled={saving} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50">
                        <X size={16} />বাতিল
                      </button>
                      <button type="submit" disabled={saving} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-emerald-700 px-4 text-sm font-semibold text-white hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-60">
                        <Save size={16} />{saving ? "সংরক্ষণ হচ্ছে…" : "সংরক্ষণ করুন"}
                      </button>
                    </div>
                  </form>
                </>
              )}
            </section>
          </div>
        </div>
      </main>
    </div>
  );
};

export default FacilityManagement;
