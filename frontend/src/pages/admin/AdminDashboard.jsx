import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  BookOpenText,
  MessageSquareText,
  PhoneCall,
  ShieldCheck,
} from "lucide-react";

import AdminSidebar from "../../components/admin/AdminSidebar";
import AdminHeader from "../../components/admin/AdminHeader";

const AdminDashboard = () => {
  return (
    <div className="flex min-h-screen bg-slate-50">
      <AdminSidebar />

      <main className="min-w-0 flex-1">
        <AdminHeader title="অ্যাডমিন ড্যাশবোর্ড" />

        <div className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 sm:py-8 lg:px-8">
          <section className="relative isolate overflow-hidden rounded-3xl bg-gradient-to-br from-emerald-800 via-teal-800 to-slate-900 px-6 py-8 text-white shadow-lg sm:px-9 sm:py-10 lg:px-12 lg:py-12">
            <div className="absolute -right-16 -top-24 -z-10 h-72 w-72 rounded-full border-[36px] border-white/5" />
            <div className="absolute -bottom-32 right-24 -z-10 h-64 w-64 rounded-full bg-emerald-400/10 blur-2xl" />

            <div className="max-w-3xl">
              <span className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1.5 text-xs font-semibold tracking-wide text-emerald-50">
                <ShieldCheck size={15} />
                কেয়ারগাইড অ্যাডমিন প্যানেল
              </span>

              <h2 className="mt-5 text-3xl font-bold leading-tight tracking-tight sm:text-4xl lg:text-5xl">
                স্বাগতম, অ্যাডমিন
              </h2>

              <p className="mt-4 max-w-2xl text-sm leading-7 text-emerald-50/90 sm:text-base">
                স্বাস্থ্য-তথ্যভান্ডার পরিচালনা করুন এবং ব্যবহারকারীদের পাঠানো
                রিপোর্ট পর্যালোচনা করুন।
              </p>
            </div>
          </section>

          <section className="mt-9 sm:mt-11">
            <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
              <div>
                <p className="text-sm font-semibold uppercase tracking-wider text-emerald-700">
                  কাজের ক্ষেত্র
                </p>
                <h3 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">
                  অ্যাডমিন ব্যবস্থাপনা
                </h3>
              </div>
              <p className="max-w-xl text-sm leading-6 text-slate-500">
                প্রয়োজনীয় বিভাগটি বেছে নিন।
              </p>
            </div>

            <div className="grid grid-cols-1 gap-5 lg:grid-cols-3 lg:gap-6">
              <Link
                to="/admin/knowledge"
                className="group rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition duration-200 hover:-translate-y-1 hover:border-emerald-200 hover:shadow-lg focus:outline-none focus:ring-2 focus:ring-emerald-600 focus:ring-offset-2 sm:p-7"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 ring-1 ring-emerald-100">
                    <BookOpenText size={24} />
                  </div>
                  <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
                    স্বাস্থ্য-তথ্য
                  </span>
                </div>

                <h4 className="mt-6 text-xl font-bold text-slate-900">
                  নলেজ ম্যানেজমেন্ট
                </h4>
                <p className="mt-3 min-h-20 text-sm leading-7 text-slate-600">
                  বিশ্বস্ত স্বাস্থ্যবিষয়ক PDF আপলোড ও পরিচালনা করুন। সফলভাবে
                  প্রক্রিয়াকরণ শেষ হলে নথি স্বয়ংক্রিয়ভাবে অনুমোদিত হয়—আলাদা
                  অনুমোদনের ধাপ নেই।
                </p>

                <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-4 text-sm font-semibold text-emerald-800">
                  <span>নথি পরিচালনা করুন</span>
                  <ArrowUpRight
                    size={19}
                    className="transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5"
                  />
                </div>
              </Link>

              <Link
                to="/admin/reports"
                className="group rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition duration-200 hover:-translate-y-1 hover:border-sky-200 hover:shadow-lg focus:outline-none focus:ring-2 focus:ring-sky-600 focus:ring-offset-2 sm:p-7"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-sky-50 text-sky-700 ring-1 ring-sky-100">
                    <MessageSquareText size={24} />
                  </div>
                  <span className="rounded-full bg-sky-50 px-3 py-1 text-xs font-semibold text-sky-800">
                    ব্যবহারকারীর মতামত
                  </span>
                </div>

                <h4 className="mt-6 text-xl font-bold text-slate-900">
                  ব্যবহারকারীর রিপোর্ট
                </h4>
                <p className="mt-3 min-h-20 text-sm leading-7 text-slate-600">
                  জমা দেওয়া রিপোর্টের বিবরণ দেখুন, পর্যালোচনার অবস্থা হালনাগাদ
                  করুন এবং প্রয়োজন হলে অ্যাডমিনের নোট সংরক্ষণ করুন।
                </p>

                <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-4 text-sm font-semibold text-sky-800">
                  <span>রিপোর্ট দেখুন</span>
                  <ArrowUpRight
                    size={19}
                    className="transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5"
                  />
                </div>
              </Link>

              <Link
                to="/admin/emergency-contacts"
                className="group rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition duration-200 hover:-translate-y-1 hover:border-rose-200 hover:shadow-lg focus:outline-none focus:ring-2 focus:ring-rose-600 focus:ring-offset-2 sm:p-7"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-rose-50 text-rose-700 ring-1 ring-rose-100">
                    <PhoneCall size={24} />
                  </div>
                  <span className="rounded-full bg-rose-50 px-3 py-1 text-xs font-semibold text-rose-800">
                    জরুরি সেবা
                  </span>
                </div>

                <h4 className="mt-6 text-xl font-bold text-slate-900">
                  জরুরি যোগাযোগ
                </h4>
                <p className="mt-3 min-h-20 text-sm leading-7 text-slate-600">
                  জরুরি ফোন নম্বর যোগ করুন, তথ্য সম্পাদনা করুন এবং যাচাই শেষে ব্যবহারকারীদের জন্য প্রকাশ করুন।
                </p>

                <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-4 text-sm font-semibold text-rose-800">
                  <span>যোগাযোগ পরিচালনা করুন</span>
                  <ArrowUpRight size={19} className="transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
                </div>
              </Link>
            </div>
          </section>

          <div className="mt-6 flex items-start gap-3 rounded-2xl border border-emerald-100 bg-emerald-50/70 p-4 sm:mt-8 sm:p-5">
            <ShieldCheck className="mt-0.5 shrink-0 text-emerald-700" size={20} />
            <p className="text-sm leading-6 text-emerald-950">
              সহকারীর তথ্যভান্ডারে কেবল বিশ্বস্ত ও নির্ভরযোগ্য স্বাস্থ্যবিষয়ক
              নথি আপলোড করুন।
            </p>
          </div>
        </div>
      </main>
    </div>
  );
};

export default AdminDashboard;
