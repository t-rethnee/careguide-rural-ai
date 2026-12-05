
import { NavLink, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  FileText,
  MessageSquareWarning,
  Building2,
  PhoneCall,
  Home,
  LogOut,
  HeartPulse,
} from "lucide-react";

import { useAuth } from "../../context/AuthContext";

const AdminSidebar = () => {
  const { logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login", { replace: true });
  };

  const menuItems = [
    {
      name: "ড্যাশবোর্ড",
      path: "/admin",
      icon: LayoutDashboard,
    },
    {
      name: "প্রতিষ্ঠান ব্যবস্থাপনা",
      path: "/admin/facilities",
      icon: Building2,
    },
    {
      name: "জরুরি যোগাযোগ",
      path: "/admin/emergency-contacts",
      icon: PhoneCall,
    },
    {
      name: "স্বাস্থ্য তথ্য ব্যবস্থাপনা",
      path: "/admin/knowledge",
      icon: FileText,
    },
    {
      name: "ব্যবহারকারীর অভিযোগ",
      path: "/admin/reports",
      icon: MessageSquareWarning,
    },
  ];

  return (
    <aside className="flex min-h-screen w-16 shrink-0 flex-col bg-slate-900 text-white sm:w-64">
      <div className="border-b border-slate-700 p-3 sm:p-6">
        <div className="flex items-center justify-center gap-3 sm:justify-start">
          <HeartPulse size={30} className="text-emerald-400" />

          <div className="hidden sm:block">
            <h2 className="text-xl font-bold">CareGuide</h2>
            <p className="text-sm text-slate-400 mt-1">
              প্রশাসন বিভাগ
            </p>
          </div>
        </div>
      </div>

      <nav className="flex-1 space-y-2 p-2 sm:p-4">
        {menuItems.map((item) => {
          const Icon = item.icon;

          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === "/admin"}
              title={item.name}
              aria-label={item.name}
              className={({ isActive }) =>
                `flex items-center justify-center gap-3 rounded-lg px-2 py-3 transition sm:justify-start sm:px-4 ${
                  isActive
                    ? "bg-emerald-600 text-white"
                    : "text-slate-300 hover:bg-slate-800"
                }`
              }
            >
              <Icon size={20} />
              <span className="hidden text-sm font-medium sm:inline">
                {item.name}
              </span>
            </NavLink>
          );
        })}
      </nav>

      <div className="space-y-2 border-t border-slate-700 p-2 sm:p-4">
        <NavLink
          to="/dashboard"
          title="ব্যবহারকারী ড্যাশবোর্ড"
          aria-label="ব্যবহারকারী ড্যাশবোর্ড"
          className="flex items-center justify-center gap-3 rounded-lg px-2 py-3 text-slate-300 transition hover:bg-slate-800 sm:justify-start sm:px-4"
        >
          <Home size={20} />
          <span className="hidden text-sm sm:inline">ব্যবহারকারী ড্যাশবোর্ড</span>
        </NavLink>

        <button
          onClick={handleLogout}
          title="লগ আউট"
          aria-label="লগ আউট"
          className="flex w-full items-center justify-center gap-3 rounded-lg px-2 py-3 text-red-300 transition hover:bg-slate-800 sm:justify-start sm:px-4"
        >
          <LogOut size={20} />
          <span className="hidden text-sm sm:inline">লগ আউট</span>
        </button>
      </div>
    </aside>
  );
};

export default AdminSidebar;
