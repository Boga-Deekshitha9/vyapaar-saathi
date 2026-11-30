'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  LayoutDashboard,
  Mic,
  IndianRupee,
  Package,
  Receipt,
  Users,
  BarChart3,
  Settings,
  Bell,
  ChevronDown,
  Menu,
  X,
  Globe,
  Store,
  Plus,
  LogOut,
  RotateCcw,
  Home,
} from 'lucide-react';
import { BrandLogo } from '@/components/ui/BrandLogo';
import { useBusinessStore } from '@/hooks/useBusinessStore';
import { LANGUAGE_OPTIONS, BUSINESS_CATEGORY_LABELS } from '@/lib/i18n';
import { formatINR } from '@/lib/formatters';
import { LanguageCode } from '@/types';
import { getActiveBusiness, logoutUser } from '@/services/auth';

const NAV_ITEMS = [
  { href: '/dashboard', label: 'Overview', icon: LayoutDashboard },
  { href: '/dashboard/voice', label: 'Voice Assistant', icon: Mic, featured: true },
  { href: '/dashboard/sales', label: 'Sales', icon: IndianRupee },
  { href: '/dashboard/inventory', label: 'Inventory', icon: Package },
  { href: '/dashboard/expenses', label: 'Expenses', icon: Receipt },
  { href: '/dashboard/customers', label: 'Customers & Payments', icon: Users },
  { href: '/dashboard/reports', label: 'Reports & Insights', icon: BarChart3 },
  { href: '/dashboard/settings', label: 'Settings', icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter ? useRouter() : null;
  const {
    businesses,
    activeBusiness,
    language,
    lowStockProducts,
    outOfStockProducts,
    totalPendingPayments,
    businessDataStatus,
    businessDataError,
    isDemoSession,
    refreshInventoryAndSales,
    setLanguage,
    setActiveBusinessId,
    resetDemoData,
  } = useBusinessStore();

  // Real auth business data takes priority over mock
  const realBusiness = getActiveBusiness();
  const displayName = realBusiness?.business_name || activeBusiness.name;
  const displayOwner = realBusiness?.contact_name || activeBusiness.ownerName;

  const handleLogout = async () => {
    await logoutUser();
    if (typeof window !== 'undefined') window.location.href = '/login';
  };

  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [bizOpen, setBizOpen] = useState(false);

  const alertCount = lowStockProducts.length + outOfStockProducts.length;

  const isActiveRoute = (href: string) => {
    if (href === '/dashboard') return pathname === '/dashboard';
    return pathname.startsWith(href);
  };

  const renderNavLinks = (onNavigate?: () => void) => (
    <nav className="flex-1 space-y-1 px-3 py-3" aria-label="Main navigation">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        const active = isActiveRoute(item.href);
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={onNavigate}
            className={`group flex items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors ${
              active
                ? 'bg-[#164E4A] text-white shadow-xs'
                : item.featured
                ? 'bg-[#E5F0E9]/70 text-[#164E4A] hover:bg-[#E5F0E9]'
                : 'text-[#20332F] hover:bg-[#F8F7F2]'
            }`}
          >
            <span className="flex items-center gap-3">
              <Icon
                className={`h-4 w-4 shrink-0 ${
                  active
                    ? 'text-[#E6A23C]'
                    : item.featured
                    ? 'text-[#164E4A]'
                    : 'text-[#718078] group-hover:text-[#164E4A]'
                }`}
              />
              <span>{item.label}</span>
            </span>
            {item.featured && !active && (
              <span className="rounded-md bg-[#E6A23C]/20 px-1.5 py-0.5 text-[10px] font-semibold text-[#9E6814]">
                Voice
              </span>
            )}
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div className="flex min-h-screen bg-[#F8F7F2] text-[#20332F]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 border-r border-[#E7E9E3] bg-white">
        <div className="flex h-16 items-center justify-between border-b border-[#E7E9E3] px-5">
          <Link href="/" className="focus:outline-none">
            <BrandLogo subtitle="Voice AI Companion" />
          </Link>
        </div>

        {/* Selected Business Switcher */}
        <div className="relative border-b border-[#E7E9E3] p-3">
          <button
            type="button"
            onClick={() => {
              setBizOpen((v) => !v);
              setNotifOpen(false);
              setProfileOpen(false);
            }}
            className="flex w-full items-center justify-between rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] px-3 py-2.5 text-left hover:border-[#23766D]/40 transition-colors cursor-pointer"
          >
            <div className="min-w-0 flex items-center gap-2.5">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#E5F0E9] text-[#164E4A]">
                <Store className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-[#20332F]">
                  {displayName}
                </p>
                <p className="truncate text-[11px] text-[#718078]">
                  {BUSINESS_CATEGORY_LABELS[activeBusiness.category]?.label || 'Retail'}
                </p>
              </div>
            </div>
            <ChevronDown className="h-4 w-4 shrink-0 text-[#718078]" />
          </button>

          {bizOpen && (
            <div className="absolute left-3 right-3 top-[68px] z-30 rounded-xl border border-[#E7E9E3] bg-white p-1.5 shadow-lg">
              <p className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-[#718078]">
                Switch Sample Business
              </p>
              {businesses.map((biz) => (
                <button
                  key={biz.id}
                  type="button"
                  onClick={() => {
                    setActiveBusinessId(biz.id);
                    setBizOpen(false);
                  }}
                  className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs transition-colors cursor-pointer ${
                    biz.id === activeBusiness.id
                      ? 'bg-[#E5F0E9] font-semibold text-[#164E4A]'
                      : 'text-[#20332F] hover:bg-[#F8F7F2]'
                  }`}
                >
                  <span className="truncate">{biz.name}</span>
                  <span className="ml-2 text-[10px] text-[#718078]">
                    {biz.ownerName}
                  </span>
                </button>
              ))}
              <Link
                href="/onboarding"
                onClick={() => setBizOpen(false)}
                className="mt-1 flex items-center gap-2 rounded-lg border-t border-[#E7E9E3] px-2.5 py-2 text-xs font-medium text-[#164E4A] hover:bg-[#F8F7F2]"
              >
                <Plus className="h-3.5 w-3.5" />
                Set up new business
              </Link>
            </div>
          )}
        </div>

        {renderNavLinks()}

        {/* Voice Quick Card in Sidebar */}
        <div className="m-3 rounded-xl border border-[#164E4A]/15 bg-[#E5F0E9]/70 p-3.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-[#164E4A]">
            <Mic className="h-4 w-4 text-[#164E4A]" />
            <span>Voice-First Entry</span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-[#718078]">
            Speak naturally in Telugu, Hindi, or English to record sales & stock.
          </p>
          <Link
            href="/dashboard/voice"
            className="mt-2.5 inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#164E4A] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#23766D] transition-colors"
          >
            <Mic className="h-3.5 w-3.5 text-[#E6A23C]" />
            Open Voice Assistant
          </Link>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="fixed inset-0 bg-[#20332F]/40 backdrop-blur-[2px]"
            onClick={() => setMobileNavOpen(false)}
          />
          <aside className="fixed inset-y-0 left-0 flex w-72 flex-col border-r border-[#E7E9E3] bg-white shadow-xl">
            <div className="flex h-16 items-center justify-between border-b border-[#E7E9E3] px-4">
              <BrandLogo subtitle="Voice AI Companion" />
              <button
                type="button"
                onClick={() => setMobileNavOpen(false)}
                className="rounded-lg p-1.5 text-[#718078] hover:bg-[#F8F7F2]"
                aria-label="Close navigation menu"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="border-b border-[#E7E9E3] px-4 py-3">
              <p className="text-xs font-semibold text-[#20332F]">
                {displayName}
              </p>
              <p className="text-[11px] text-[#718078]">
                {activeBusiness.location}
              </p>
            </div>
            {renderNavLinks(() => setMobileNavOpen(false))}
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col lg:pl-64 min-w-0">
        {/* Top Header */}
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-[#E7E9E3] bg-white/95 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              className="rounded-lg border border-[#E7E9E3] p-2 text-[#20332F] hover:bg-[#F8F7F2] lg:hidden cursor-pointer"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs text-[#718078]">
              <span className="inline-block h-2 w-2 rounded-full bg-[#36845B]" />
              <span>Active Workspace</span>
              <span className="text-[#E7E9E3]">•</span>
              <span className="font-medium text-[#20332F] truncate">
                {displayName}
              </span>
              {isDemoSession && (
                <span className="rounded-full bg-[#FEF7EA] px-2 py-0.5 text-[10px] font-semibold text-[#9E6814]">
                  DEMO
                </span>
              )}
            </div>
            <span className="text-sm font-semibold text-[#20332F] sm:hidden truncate">
              {displayName}
            </span>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            {/* Language Selector */}
            <div className="flex items-center gap-1.5 rounded-lg border border-[#E7E9E3] bg-[#F8F7F2] px-2.5 py-1.5">
              <Globe className="h-3.5 w-3.5 text-[#164E4A] shrink-0" />
              <label htmlFor="header-lang-select" className="sr-only">
                Preferred Language
              </label>
              <select
                id="header-lang-select"
                value={language}
                onChange={(e) => setLanguage(e.target.value as LanguageCode)}
                className="bg-transparent text-xs font-medium text-[#20332F] focus:outline-none cursor-pointer"
              >
                {LANGUAGE_OPTIONS.map((opt) => (
                  <option key={opt.code} value={opt.code}>
                    {opt.nativeName} ({opt.name})
                  </option>
                ))}
              </select>
            </div>

            {/* Notification Bell */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((v) => !v);
                  setProfileOpen(false);
                }}
                className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-[#E7E9E3] bg-white text-[#20332F] hover:bg-[#F8F7F2] cursor-pointer"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {alertCount > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#E6A23C] px-1 text-[10px] font-bold text-[#20332F]">
                    {alertCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 top-11 z-30 w-80 rounded-xl border border-[#E7E9E3] bg-white p-3 shadow-xl">
                  <div className="flex items-center justify-between border-b border-[#E7E9E3] pb-2">
                    <span className="text-xs font-semibold text-[#20332F]">
                      Business Alerts
                    </span>
                    <span className="text-[11px] text-[#718078]">
                      {alertCount} stock alerts
                    </span>
                  </div>
                  <div className="mt-2 space-y-2 max-h-64 overflow-y-auto">
                    {outOfStockProducts.map((p) => (
                      <Link
                        key={p.id}
                        href="/dashboard/inventory"
                        onClick={() => setNotifOpen(false)}
                        className="block rounded-lg border border-[#C85B52]/20 bg-[#FDF1F0] p-2.5 text-xs hover:opacity-90"
                      >
                        <p className="font-semibold text-[#C85B52]">
                          Out of stock: {p.name}
                        </p>
                        <p className="mt-0.5 text-[11px] text-[#718078]">
                          0 {p.unit} remaining — reorder soon.
                        </p>
                      </Link>
                    ))}
                    {lowStockProducts.map((p) => (
                      <Link
                        key={p.id}
                        href="/dashboard/inventory"
                        onClick={() => setNotifOpen(false)}
                        className="block rounded-lg border border-[#D99A38]/25 bg-[#FEF7EA] p-2.5 text-xs hover:opacity-90"
                      >
                        <p className="font-semibold text-[#9E6814]">
                          Low stock: {p.name}
                        </p>
                        <p className="mt-0.5 text-[11px] text-[#718078]">
                          Only {p.quantity} {p.unit} left (threshold {p.lowStockThreshold}).
                        </p>
                      </Link>
                    ))}
                    <Link
                      href="/dashboard/customers"
                      onClick={() => setNotifOpen(false)}
                      className="block rounded-lg border border-[#E7E9E3] bg-[#F8F7F2] p-2.5 text-xs hover:bg-[#E5F0E9]/50"
                    >
                      <p className="font-semibold text-[#164E4A]">
                        Pending customer dues: {formatINR(totalPendingPayments)}
                      </p>
                      <p className="mt-0.5 text-[11px] text-[#718078]">
                        View customers & record incoming payments.
                      </p>
                    </Link>
                  </div>
                </div>
              )}
            </div>

            {/* Profile Menu */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setProfileOpen((v) => !v);
                  setNotifOpen(false);
                }}
                className="flex items-center gap-2 rounded-lg border border-[#E7E9E3] bg-white py-1 pl-1.5 pr-2.5 hover:bg-[#F8F7F2] cursor-pointer"
              >
                <div className="flex h-7 w-7 items-center justify-center rounded-md bg-[#164E4A] text-xs font-bold text-white">
                  {displayOwner.slice(0, 1).toUpperCase()}
                </div>
                <span className="hidden md:inline text-xs font-medium text-[#20332F]">
                  {displayOwner}
                </span>
                <ChevronDown className="h-3.5 w-3.5 text-[#718078]" />
              </button>

              {profileOpen && (
                <div className="absolute right-0 top-11 z-30 w-56 rounded-xl border border-[#E7E9E3] bg-white p-1.5 shadow-xl">
                  <div className="border-b border-[#E7E9E3] px-3 py-2">
                    <p className="text-xs font-semibold text-[#20332F]">
                      {displayOwner}
                    </p>
                    <p className="truncate text-[11px] text-[#718078]">
                      {displayName}
                    </p>
                  </div>
                  <Link
                    href="/dashboard/settings"
                    onClick={() => setProfileOpen(false)}
                    className="mt-1 flex items-center gap-2 rounded-lg px-3 py-2 text-xs text-[#20332F] hover:bg-[#F8F7F2]"
                  >
                    <Settings className="h-3.5 w-3.5 text-[#718078]" />
                    Business Settings
                  </Link>
                  <Link
                    href="/onboarding"
                    onClick={() => setProfileOpen(false)}
                    className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs text-[#20332F] hover:bg-[#F8F7F2]"
                  >
                    <Store className="h-3.5 w-3.5 text-[#718078]" />
                    New Business Onboarding
                  </Link>
                  <Link
                    href="/"
                    onClick={() => setProfileOpen(false)}
                    className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs text-[#20332F] hover:bg-[#F8F7F2]"
                  >
                    <Home className="h-3.5 w-3.5 text-[#718078]" />
                    Landing Page
                  </Link>
                  <button
                    type="button"
                    onClick={() => {
                      setProfileOpen(false);
                      handleLogout();
                    }}
                    className="mt-1 flex w-full items-center gap-2 rounded-lg border-t border-[#E7E9E3] px-3 py-2 text-xs text-[#C85B52] hover:bg-[#FDF1F0] cursor-pointer"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 px-4 py-6 pb-24 sm:px-6 lg:pb-8">
          <div className="mx-auto max-w-7xl">
            {businessDataStatus === 'loading' && (
              <p
                role="status"
                className="mb-4 rounded-lg border border-[#164E4A]/15 bg-[#E5F0E9]/60 px-3 py-2 text-xs text-[#164E4A]"
              >
                Loading live business records…
              </p>
            )}
            {businessDataStatus === 'error' && (
              <div
                role="alert"
                className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#C85B52]/25 bg-[#FDF1F0] px-3 py-2 text-xs text-[#9E3F38]"
              >
                <span>
                  Could not load live business records
                  {businessDataError ? `: ${businessDataError}` : '.'}
                </span>
                <button
                  type="button"
                  onClick={() =>
                    void refreshInventoryAndSales().catch((error) =>
                      console.error('Business data retry failed', error)
                    )
                  }
                  className="font-semibold underline"
                >
                  Retry
                </button>
              </div>
            )}
            {children}
          </div>
        </main>

        {/* Mobile Bottom Quick Navigation */}
        <nav
          className="fixed bottom-0 inset-x-0 z-20 flex items-center justify-around border-t border-[#E7E9E3] bg-white px-2 py-1.5 lg:hidden"
          aria-label="Mobile quick navigation"
        >
          {[
            { href: '/dashboard', label: 'Overview', icon: LayoutDashboard },
            { href: '/dashboard/sales', label: 'Sales', icon: IndianRupee },
            { href: '/dashboard/voice', label: 'Voice', icon: Mic, isVoice: true },
            { href: '/dashboard/inventory', label: 'Stock', icon: Package },
            { href: '/dashboard/customers', label: 'Dues', icon: Users },
          ].map((item) => {
            const Icon = item.icon;
            const active = isActiveRoute(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex flex-col items-center gap-0.5 rounded-lg px-3 py-1 text-[11px] font-medium ${
                  item.isVoice
                    ? 'text-[#164E4A]'
                    : active
                    ? 'text-[#164E4A]'
                    : 'text-[#718078]'
                }`}
              >
                <span
                  className={`flex h-7 w-7 items-center justify-center rounded-full ${
                    item.isVoice
                      ? 'bg-[#164E4A] text-[#E6A23C] shadow-xs'
                      : active
                      ? 'bg-[#E5F0E9] text-[#164E4A]'
                      : ''
                  }`}
                >
                  <Icon className="h-4 w-4" />
                </span>
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>
    </div>
  );
}
