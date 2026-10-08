import React from "react";
import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  BusFront,
  Smartphone,
  Route,
  MapPin,
  CalendarDays,
  Users,
  Coins,
  Ticket,
  CreditCard,
  Navigation,
  BarChart3,
  ShieldCheck,
} from "lucide-react";

const navItems = [
  { name: "Dashboard", path: "/", icon: LayoutDashboard },
  { name: "Buses", path: "/buses", icon: BusFront },
  { name: "Devices", path: "/devices", icon: Smartphone },
  { name: "Routes", path: "/routes", icon: Route },
  { name: "Stops", path: "/stops", icon: MapPin },
  { name: "Trips", path: "/trips", icon: CalendarDays },
  { name: "Conductors", path: "/conductors", icon: Users },
  { name: "Fares", path: "/fares", icon: Coins },
  { name: "Tickets", path: "/tickets", icon: Ticket },
  { name: "Payments", path: "/payments", icon: CreditCard },
  { name: "Live Tracking", path: "/tracking", icon: Navigation },
  { name: "Reports", path: "/reports", icon: BarChart3 },
];

export const Sidebar: React.FC = () => {
  return (
    <aside className="w-64 bg-slate-900 border-r border-slate-800 flex flex-col shrink-0 min-h-screen">
      {/* Brand Header */}
      <div className="h-16 flex items-center px-6 border-b border-slate-800">
        <div className="flex items-center gap-2">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-sky-600 to-indigo-600 flex items-center justify-center shadow-lg shadow-sky-500/20">
            <ShieldCheck className="w-5 h-5 text-white" />
          </div>
          <div>
            <span className="font-extrabold text-lg text-white tracking-tight">BusPay</span>
            <span className="text-[10px] text-sky-400 font-bold block uppercase tracking-wider">
              Control Center
            </span>
          </div>
        </div>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-semibold transition-all duration-150 ${
                  isActive
                    ? "bg-sky-500/10 text-sky-400 border border-sky-500/20 shadow-sm"
                    : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/60"
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{item.name}</span>
            </NavLink>
          );
        })}
      </nav>

      {/* System Status Footer */}
      <div className="p-4 border-t border-slate-800">
        <div className="bg-slate-950/60 rounded-lg p-3 border border-slate-800/80">
          <div className="flex items-center gap-2 mb-1">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
            <span className="text-xs font-semibold text-slate-300">Transit Core Active</span>
          </div>
          <p className="text-[11px] text-slate-500">v1.0.0 • KSCST Transit Standard</p>
        </div>
      </div>
    </aside>
  );
};
