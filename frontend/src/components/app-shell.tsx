"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  ArrowUpRight,
  BarChart3,
  BookOpenText,
  Database,
  FlaskConical,
  LayoutDashboard,
  Menu,
  X,
} from "lucide-react";
import { useState } from "react";

const navigation = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/datasets", label: "Sample data", icon: Database },
  { href: "/signals", label: "Signal evaluation", icon: Activity },
  { href: "/optimizer", label: "Optimizer", icon: FlaskConical },
  { href: "/experiments", label: "Experiments", icon: BarChart3 },
  { href: "/research", label: "Research notes", icon: BookOpenText },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const currentPage =
    navigation.find((item) => item.href === pathname)?.label ?? "IR-Latency Optimizer";

  return (
    <div className="app-frame">
      {mobileOpen && (
        <button
          aria-label="Close navigation"
          className="mobile-backdrop"
          onClick={() => setMobileOpen(false)}
        />
      )}
      <aside className={`sidebar ${mobileOpen ? "sidebar-open" : ""}`}>
        <div className="brand-lockup">
          <div className="brand-mark">
            <Activity size={19} strokeWidth={2.5} />
          </div>
          <div>
            <p className="brand-name">IR OPTIMIZER</p>
            <p className="brand-caption">Research workspace</p>
          </div>
          <button
            aria-label="Close navigation"
            className="icon-button mobile-close"
            onClick={() => setMobileOpen(false)}
          >
            <X size={19} />
          </button>
        </div>

        <div className="workspace-switcher">
          <span className="workspace-dot" />
          <span>Local research demo</span>
        </div>

        <p className="nav-heading">WORKSPACE</p>
        <nav className="primary-nav" aria-label="Main navigation">
          {navigation.map(({ href, label, icon: Icon }) => {
            const active = pathname === href;
            return (
              <Link
                aria-current={active ? "page" : undefined}
                className={`nav-link ${active ? "nav-link-active" : ""}`}
                href={href}
                key={href}
                onClick={() => setMobileOpen(false)}
              >
                <Icon size={18} strokeWidth={1.9} />
                <span>{label}</span>
                {active && <span className="nav-active-indicator" />}
              </Link>
            );
          })}
        </nav>

        <div className="sidebar-bottom">
          <div className="research-note">
            <div className="research-note-icon">
              <BookOpenText size={17} />
            </div>
            <p className="research-note-title">Built for research</p>
            <p className="research-note-copy">
              Simulations use assumptions, not live exchange data.
            </p>
            <Link href="/research" className="research-note-link">
              Read methodology <ArrowUpRight size={14} />
            </Link>
          </div>
          <div className="profile-row">
            <div className="profile-avatar">IR</div>
            <div className="profile-info">
              <p>Project workspace</p>
              <span>Local demo · no account</span>
            </div>
            <span className="online-indicator" title="Local workspace" />
          </div>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <button
            aria-label="Open navigation"
            className="icon-button mobile-menu"
            onClick={() => setMobileOpen(true)}
          >
            <Menu size={20} />
          </button>
          <div className="breadcrumbs">
            <span>Workspace</span>
            <span className="breadcrumb-divider">/</span>
            <strong>{currentPage}</strong>
          </div>
          <div className="topbar-right">
            <span className="demo-pill">
              <span /> SIMULATION MODE
            </span>
            <div className="topbar-avatar">YP</div>
          </div>
        </header>
        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
