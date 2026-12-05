import { NavLink, useNavigate } from "react-router-dom";
import {
  Boxes,
  Compass,
  FileText,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Network,
  Search,
  Settings,
  Sparkles,
  StickyNote,
  History,
  Menu,
  X,
  Command,
} from "lucide-react";
import clsx from "clsx";
import { useAuthStore } from "@/store/auth";
import { useUiStore } from "@/store/ui";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/documents", label: "Documents", icon: FileText },
  { to: "/notes", label: "Notes", icon: StickyNote },
  { to: "/graph", label: "Graph Explorer", icon: Network },
  { to: "/entities", label: "Entities", icon: Boxes },
  { to: "/search", label: "Search", icon: Search },
  { to: "/assistant", label: "Assistant", icon: Sparkles },
  { to: "/discoveries", label: "Discoveries", icon: Compass },
  { to: "/timeline", label: "Timeline", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
];

function Logo() {
  return (
    <div className="flex items-center gap-2.5">
      <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-accent-deep shadow-glow">
        <GitBranch size={18} className="text-white" />
      </div>
      <div className="leading-tight">
        <p className="text-sm font-bold tracking-tight text-white">PKGE</p>
        <p className="text-[10px] font-medium uppercase tracking-[0.18em] text-ink-500">Knowledge Graph</p>
      </div>
    </div>
  );
}

export function Sidebar() {
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();
  const sidebarOpen = useUiStore((state) => state.sidebarOpen);
  const setSidebar = useUiStore((state) => state.setSidebar);
  const setPalette = useUiStore((state) => state.setPalette);

  const initials = (user?.display_name || user?.email || "?")
    .split(/\s+/)
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  return (
    <>
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 backdrop-blur-sm lg:hidden"
          onClick={() => setSidebar(false)}
        />
      )}
      <aside
        className={clsx(
          "fixed inset-y-0 left-0 z-40 flex w-[248px] flex-col border-r border-white/[0.06] bg-ink-900/80 backdrop-blur-2xl transition-transform duration-200 lg:translate-x-0",
          sidebarOpen ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex items-center justify-between px-5 py-5">
          <Logo />
          <button
            className="rounded-lg p-1.5 text-ink-400 hover:bg-white/[0.06] hover:text-white lg:hidden"
            onClick={() => setSidebar(false)}
            aria-label="Close navigation"
          >
            <X size={18} />
          </button>
        </div>

        <button
          onClick={() => setPalette(true)}
          className="mx-3 mb-3 flex items-center gap-2 rounded-xl border border-white/[0.07] bg-white/[0.03] px-3 py-2 text-left text-sm text-ink-400 transition hover:border-white/[0.14] hover:bg-white/[0.05] hover:text-ink-200"
        >
          <Search size={15} />
          <span className="flex-1">Quick find…</span>
          <span className="flex items-center gap-0.5 rounded-md border border-white/[0.08] bg-white/[0.04] px-1.5 py-0.5 text-[10px] font-semibold text-ink-400">
            <Command size={10} />K
          </span>
        </button>

        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 pb-4 no-scrollbar">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setSidebar(false)}
              className={({ isActive }) =>
                clsx(
                  "group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition",
                  isActive
                    ? "bg-gradient-to-r from-accent/20 to-transparent text-white"
                    : "text-ink-300 hover:bg-white/[0.05] hover:text-white",
                )
              }
            >
              {({ isActive }) => (
                <>
                  <item.icon
                    size={17}
                    className={clsx("transition", isActive ? "text-accent-soft" : "text-ink-500 group-hover:text-ink-300")}
                  />
                  <span className="flex-1">{item.label}</span>
                  {isActive && <span className="h-1.5 w-1.5 rounded-full bg-accent-soft" />}
                </>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-white/[0.06] p-3">
          <div className="flex items-center gap-3 rounded-xl px-2 py-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-accent/70 to-sky/50 text-xs font-bold text-white">
              {initials}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-white">{user?.display_name || "Account"}</p>
              <p className="truncate text-[11px] text-ink-500">{user?.email}</p>
            </div>
            <button
              onClick={async () => {
                await logout();
                navigate("/login");
              }}
              className="rounded-lg p-1.5 text-ink-500 transition hover:bg-white/[0.06] hover:text-rose"
              title="Sign out"
              aria-label="Sign out"
            >
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}

export function MobileTopbar() {
  const setSidebar = useUiStore((state) => state.setSidebar);
  return (
    <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-white/[0.06] bg-ink-900/70 px-4 py-3 backdrop-blur-xl lg:hidden">
      <button
        onClick={() => setSidebar(true)}
        className="rounded-lg p-1.5 text-ink-300 hover:bg-white/[0.06] hover:text-white"
        aria-label="Open navigation"
      >
        <Menu size={20} />
      </button>
      <Logo />
    </header>
  );
}
