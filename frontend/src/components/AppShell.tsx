import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  BarChart3,
  Boxes,
  Camera,
  Clock,
  FileText,
  FolderSearch,
  GitBranch,
  IndianRupee,
  LayoutDashboard,
  LogOut,
  Menu,
  Scale,
  Settings,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../lib/auth";
import { BrandLogo } from "./ui/DesignSystem";
import { TopUtilityBar } from "./TopUtilityBar";

const NAV_ITEMS = [
  { to: "/app", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/app/challans", label: "Challans", icon: FileText },
  { to: "/app/workers", label: "Job Workers", icon: Users },
  { to: "/app/materials", label: "Materials", icon: Boxes },
  { to: "/app/reconciliation", label: "Reconciliation", icon: Scale },
  { to: "/app/disputes", label: "Disputes", icon: AlertTriangle },
  { to: "/app/evidence", label: "Evidence", icon: FolderSearch },
  { to: "/app/reports", label: "Reports", icon: BarChart3 },
  { to: "/app/settings", label: "Settings", icon: Settings },
];

const AI_NAV_ITEMS = [
  { to: "/app/ai/verification", label: "Material Verification", icon: Camera },
  { to: "/app/ai/genealogy", label: "Material Genealogy", icon: GitBranch },
  { to: "/app/ai/predictions", label: "Delay Prediction", icon: Clock },
  { to: "/app/ai/disputes", label: "Intelligent Disputes", icon: Sparkles },
  { to: "/app/ai/capital", label: "Working Capital", icon: IndianRupee },
];

export function AppShell() {
  const { user, workshop, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-white border-r border-[#DDE2DC]">
      <div>
        <div className="flex items-center justify-between border-b border-[#DDE2DC] px-5 py-4">
          <NavLink to="/" className="focus:outline-none">
            <BrandLogo />
          </NavLink>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="rounded p-1 text-[#68736D] hover:bg-[#EAE8E0] lg:hidden"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="border-b border-[#DDE2DC] bg-[#F7F6F1] px-5 py-3">
          <p className="text-[11px] font-medium uppercase tracking-wider text-[#68736D]">Workshop</p>
          <p className="truncate text-sm font-semibold text-[#343B38]">{workshop?.name || "Workshop"}</p>
          <p className="text-xs text-[#68736D]">{workshop?.city || "India"}</p>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-[#E4EBE6] text-[#315B48]"
                      : "text-[#68736D] hover:bg-[#F7F6F1] hover:text-[#343B38]"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}

          <div className="pt-4 pb-1 px-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-[#68736D]">
              Manufacturing Intelligence
            </p>
          </div>
          {AI_NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-[#E4EBE6] text-[#315B48]"
                      : "text-[#68736D] hover:bg-[#F7F6F1] hover:text-[#343B38]"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-[#DDE2DC] p-4">
        <div className="mb-3 flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#E4EBE6] text-xs font-semibold text-[#315B48]">
            {user?.full_name?.slice(0, 2).toUpperCase() || "KT"}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-[#343B38]">{user?.full_name}</p>
            <p className="truncate text-xs capitalize text-[#68736D]">
              {user?.role === "admin" ? "Principal Admin" : "Workshop Staff"}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-md border border-[#DDE2DC] bg-[#F7F6F1] px-3 py-1.5 text-xs font-medium text-[#343B38] hover:bg-[#EAE8E0]"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#F7F6F1] text-[#343B38]">
      {/* Mobile Header */}
      <header className="no-print sticky top-0 z-30 flex items-center justify-between border-b border-[#DDE2DC] bg-white px-4 py-3 lg:hidden">
        <BrandLogo size="sm" />
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          className="rounded-md border border-[#DDE2DC] p-2 text-[#343B38]"
        >
          <Menu className="h-5 w-5" />
        </button>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="no-print fixed inset-0 z-40 flex lg:hidden">
          <div className="fixed inset-0 bg-[#343B38]/30" onClick={() => setMobileOpen(false)} />
          <div className="relative z-50 w-64 max-w-[80vw]">{sidebarContent}</div>
        </div>
      )}

      <div className="flex min-h-screen">
        <aside className="no-print hidden w-64 shrink-0 lg:block">
          <div className="sticky top-0 h-screen">{sidebarContent}</div>
        </aside>

        <main className="min-w-0 flex-1 px-4 py-6 sm:px-8 lg:py-8">
          <div className="mx-auto max-w-7xl">
            <TopUtilityBar />
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
