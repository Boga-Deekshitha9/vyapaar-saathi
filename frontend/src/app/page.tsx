import React from 'react';
import Link from 'next/link';
import {
  Mic,
  ArrowRight,
  CheckCircle2,
  TrendingUp,
  Package,
  ShieldCheck,
  Languages,
  Sparkles,
  Store,
  Scissors,
  ShoppingBasket,
  Gem,
  Utensils,
  Palette,
  Shirt,
  BarChart3,
  Clock,
} from 'lucide-react';
import { BrandLogo } from '@/components/ui/BrandLogo';
import { DemoAccessButton } from '@/components/DemoAccessButton';

const SUPPORTED_CATEGORIES = [
  { name: 'Saree & Clothing', icon: Shirt, sample: 'Silk, cotton & festive stock' },
  { name: 'Boutiques', icon: Sparkles, sample: 'Custom outfits & bridal orders' },
  { name: 'Grocery Stores', icon: ShoppingBasket, sample: 'Daily staples & quick billing' },
  { name: 'Jewellery', icon: Gem, sample: 'Sets, weight & repair dues' },
  { name: 'Tailoring', icon: Scissors, sample: 'Stitching orders & advances' },
  { name: 'Handicrafts', icon: Palette, sample: 'Artisan pieces & craft fairs' },
  { name: 'Home Food', icon: Utensils, sample: 'Pickles, snacks & tiffin boxes' },
  { name: 'Local Shops', icon: Store, sample: 'Any neighbourhood business' },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[#F8F7F2] text-[#20332F]">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-[#E7E9E3] bg-[#F8F7F2]/95 backdrop-blur-sm">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="focus:outline-none">
            <BrandLogo subtitle="Voice-First Business AI" />
          </Link>

          <nav className="hidden md:flex items-center gap-7 text-sm font-medium text-[#718078]">
            <a href="#how-it-works" className="hover:text-[#164E4A] transition-colors">
              How it works
            </a>
            <a href="#categories" className="hover:text-[#164E4A] transition-colors">
              Businesses
            </a>
            <a href="#multilingual" className="hover:text-[#164E4A] transition-colors">
              Languages
            </a>
            <DemoAccessButton
              className="inline-flex items-center gap-1.5 text-sm font-medium text-[#164E4A] hover:text-[#23766D] transition-colors"
              label="Get a Demo"
            />
          </nav>

          <div className="flex items-center gap-2.5">
            <Link
              href="/login"
              className="hidden sm:inline-flex h-9 items-center rounded-lg border border-[#E7E9E3] bg-white px-3.5 text-sm font-medium text-[#20332F] hover:bg-[#F8F7F2] transition-colors"
            >
              Sign in
            </Link>
            <DemoAccessButton className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#164E4A] px-4 text-sm font-medium text-white hover:bg-[#23766D] transition-colors" />
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="mx-auto max-w-7xl px-4 pt-12 pb-16 sm:px-6 lg:px-8 lg:pt-16 lg:pb-20">
        <div className="grid items-center gap-10 lg:grid-cols-12 lg:gap-12">
          {/* Left Copy */}
          <div className="lg:col-span-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#164E4A]/15 bg-[#E5F0E9] px-3 py-1 text-xs font-semibold text-[#164E4A]">
              <Languages className="h-3.5 w-3.5" />
              <span>Telugu • Hindi • English Voice Companion</span>
            </div>

            <h1 className="mt-5 text-3xl font-bold tracking-tight text-[#20332F] sm:text-5xl sm:leading-[1.12]">
              Your business.
              <br />
              Your language.
              <br />
              <span className="text-[#164E4A]">Your voice.</span>
            </h1>

            <p className="mt-5 max-w-xl text-base leading-relaxed text-[#718078] sm:text-lg">
              Manage sales, stock, expenses and customers naturally with your
              multilingual AI business companion. Built for India’s local shop
              owners, home entrepreneurs and first-time business leaders.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3.5">
              <Link
                href="/onboarding"
                className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-[#164E4A] px-6 text-sm font-semibold text-white shadow-sm hover:bg-[#23766D] transition-colors"
              >
                Get Started
                <ArrowRight className="h-4 w-4" />
              </Link>
              <DemoAccessButton className="inline-flex h-11 items-center justify-center gap-2 rounded-xl border border-[#E7E9E3] bg-white px-6 text-sm font-semibold text-[#20332F] hover:bg-[#E5F0E9]/50 transition-colors" />
            </div>

            <div className="mt-8 grid grid-cols-3 gap-4 border-t border-[#E7E9E3] pt-6">
              <div>
                <p className="text-lg font-bold text-[#164E4A] tabular-nums">3 Languages</p>
                <p className="text-xs text-[#718078]">Telugu, Hindi & English</p>
              </div>
              <div>
                <p className="text-lg font-bold text-[#164E4A] tabular-nums">1-Tap Confirm</p>
                <p className="text-xs text-[#718078]">Always verify before saving</p>
              </div>
              <div>
                <p className="text-lg font-bold text-[#164E4A] tabular-nums">INR Ledger</p>
                <p className="text-xs text-[#718078]">Revenue vs. real profit</p>
              </div>
            </div>
          </div>

          {/* Right Product Preview */}
          <div className="lg:col-span-6">
            <div className="rounded-2xl border border-[#E7E9E3] bg-white p-4 shadow-[0_14px_40px_-14px_rgba(22,78,74,0.14)] sm:p-5">
              {/* Preview Header */}
              <div className="flex items-center justify-between border-b border-[#E7E9E3] pb-3.5">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#164E4A] text-white">
                    <Store className="h-4 w-4" />
                  </div>
                  <div>
                    <p className="text-xs font-semibold text-[#20332F]">
                      Lakshmi Saree Collections
                    </p>
                    <p className="text-[11px] text-[#718078]">
                      Vijayawada • Telugu & English
                    </p>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-md bg-[#E5F0E9] px-2 py-0.5 text-[11px] font-semibold text-[#164E4A]">
                  Live Prototype
                </span>
              </div>

              {/* Mini KPI Row */}
              <div className="mt-4 grid grid-cols-3 gap-2.5">
                <div className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] p-3">
                  <p className="text-[11px] text-[#718078]">Today’s Sales</p>
                  <p className="mt-1 text-base font-bold text-[#20332F] tabular-nums">
                    ₹12,450
                  </p>
                </div>
                <div className="rounded-xl border border-[#E7E9E3] bg-[#E5F0E9]/60 p-3">
                  <p className="text-[11px] text-[#164E4A]">Est. Profit</p>
                  <p className="mt-1 text-base font-bold text-[#36845B] tabular-nums">
                    ₹4,850
                  </p>
                </div>
                <div className="rounded-xl border border-[#E7E9E3] bg-[#FEF7EA] p-3">
                  <p className="text-[11px] text-[#9E6814]">Pending Dues</p>
                  <p className="mt-1 text-base font-bold text-[#20332F] tabular-nums">
                    ₹3,200
                  </p>
                </div>
              </div>

              {/* Voice Interaction Preview */}
              <div className="mt-4 rounded-xl border border-[#164E4A]/15 bg-[#F8F7F2] p-4">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#164E4A]">
                    <Mic className="h-3.5 w-3.5 text-[#E6A23C]" />
                    Voice Assistant Preview
                  </span>
                  <span className="text-[11px] text-[#718078]">Illustrative Example</span>
                </div>

                <div className="mt-3 space-y-2.5">
                  <div className="ml-auto max-w-[85%] rounded-xl rounded-tr-xs bg-[#164E4A] px-3.5 py-2.5 text-xs text-white">
                    “I sold three sarees for ₹2,500 each today.”
                  </div>

                  <div className="rounded-xl rounded-tl-xs border border-[#E7E9E3] bg-white p-3">
                    <p className="text-xs font-medium text-[#20332F]">
                      I understood a sale of <strong>3 sarees</strong> at{' '}
                      <strong>₹2,500</strong> each. Total:{' '}
                      <strong className="text-[#164E4A]">₹7,500</strong>.
                    </p>
                    <div className="mt-2.5 flex items-center justify-between border-t border-[#E7E9E3] pt-2 text-[11px]">
                      <span className="text-[#718078]">
                        Pochampally Ikat Saree • Qty 3
                      </span>
                      <span className="inline-flex items-center gap-1 font-semibold text-[#36845B]">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Ready to Confirm
                      </span>
                    </div>
                  </div>
                </div>

                <div className="mt-3.5 flex items-center justify-between gap-3">
                  <DemoAccessButton className="inline-flex flex-1 items-center justify-center gap-2 rounded-lg bg-[#164E4A] px-3 py-2 text-xs font-semibold text-white hover:bg-[#23766D] transition-colors" label="Try Voice Assistant" />
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Benefits Strip */}
      <section className="border-y border-[#E7E9E3] bg-white py-12">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid gap-6 md:grid-cols-3">
            <div className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2]/60 p-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#E5F0E9] text-[#164E4A]">
                <Mic className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-base font-semibold text-[#20332F]">
                No complex typing or forms
              </h3>
              <p className="mt-1.5 text-sm leading-relaxed text-[#718078]">
                Record daily sales, transport expenses, or new stock just by speaking
                naturally during busy shop hours.
              </p>
            </div>

            <div className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2]/60 p-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#E5F0E9] text-[#164E4A]">
                <TrendingUp className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-base font-semibold text-[#20332F]">
                True profit, not just sales totals
              </h3>
              <p className="mt-1.5 text-sm leading-relaxed text-[#718078]">
                Clearly separates total revenue, item cost, daily expenses, and
                pending customer credit in ₹ INR.
              </p>
            </div>

            <div className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2]/60 p-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#E5F0E9] text-[#164E4A]">
                <Package className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-base font-semibold text-[#20332F]">
                Automatic stock & credit alerts
              </h3>
              <p className="mt-1.5 text-sm leading-relaxed text-[#718078]">
                Know immediately when fast-moving items are running low and which
                customers have pending balances.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#23766D]">
            How it works
          </span>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-[#20332F] sm:text-3xl">
            From spoken words to clean business records in three steps
          </h2>
        </div>

        <div className="mt-8 grid gap-6 md:grid-cols-3">
          {[
            {
              step: '01',
              title: 'Speak in your language',
              desc: 'Tap the microphone and speak in Telugu, Hindi, or English—just like talking to a trusted store helper.',
            },
            {
              step: '02',
              title: 'Review & confirm the card',
              desc: 'Vyapaar Saathi structures item, quantity, price, and date for you to verify or edit before saving.',
            },
            {
              step: '03',
              title: 'Insights update automatically',
              desc: 'Inventory adjusts, profit estimates recalculate, and low-stock or payment reminders stay up to date.',
            },
          ].map((item) => (
            <div
              key={item.step}
              className="rounded-xl border border-[#E7E9E3] bg-white p-6"
            >
              <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-[#E5F0E9] text-xs font-bold text-[#164E4A]">
                {item.step}
              </span>
              <h3 className="mt-4 text-base font-semibold text-[#20332F]">
                {item.title}
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#718078]">
                {item.desc}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Supported Categories */}
      <section id="categories" className="border-y border-[#E7E9E3] bg-white py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <span className="text-xs font-semibold uppercase tracking-wider text-[#23766D]">
                Adaptable by design
              </span>
              <h2 className="mt-2 text-2xl font-bold tracking-tight text-[#20332F] sm:text-3xl">
                Built for every small Indian business
              </h2>
            </div>
            <Link
              href="/onboarding"
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#164E4A] hover:text-[#23766D]"
            >
              Choose your business type
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {SUPPORTED_CATEGORIES.map((cat) => {
              const Icon = cat.icon;
              return (
                <div
                  key={cat.name}
                  className="flex items-start gap-3.5 rounded-xl border border-[#E7E9E3] bg-[#F8F7F2]/70 p-4"
                >
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white border border-[#E7E9E3] text-[#164E4A]">
                    <Icon className="h-4 w-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-semibold text-[#20332F]">
                      {cat.name}
                    </h3>
                    <p className="mt-0.5 text-xs text-[#718078]">{cat.sample}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Multilingual + Insights & Trust Section */}
      <section id="multilingual" className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Multilingual Voice Card */}
          <div className="rounded-2xl border border-[#E7E9E3] bg-white p-6 sm:p-8">
            <div className="inline-flex items-center gap-2 rounded-lg bg-[#E5F0E9] px-2.5 py-1 text-xs font-semibold text-[#164E4A]">
              <Languages className="h-3.5 w-3.5" />
              Multilingual Voice-First
            </div>
            <h3 className="mt-4 text-xl font-bold text-[#20332F]">
              Speak how you naturally talk at your counter
            </h3>
            <p className="mt-2 text-sm text-[#718078]">
              Switch seamlessly between Telugu, Hindi, and English. Ideal for women
              entrepreneurs, family-run stores, and older shop owners.
            </p>

            <div className="mt-5 space-y-2.5">
              <div className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] px-4 py-3">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-[#164E4A]">
                  Telugu
                </span>
                <p className="mt-0.5 text-sm font-medium text-[#20332F]">
                  “ఈరోజు ₹2,500 చొప్పున మూడు చీరలు అమ్మాను.”
                </p>
              </div>
              <div className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] px-4 py-3">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-[#164E4A]">
                  Hindi
                </span>
                <p className="mt-0.5 text-sm font-medium text-[#20332F]">
                  “आज ₹500 किराया और ट्रांसपोर्ट पर खर्च हुए।”
                </p>
              </div>
              <div className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] px-4 py-3">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-[#164E4A]">
                  English
                </span>
                <p className="mt-0.5 text-sm font-medium text-[#20332F]">
                  “Who has pending payments this week?”
                </p>
              </div>
            </div>
          </div>

          {/* Insights & Trust Card */}
          <div className="flex flex-col justify-between rounded-2xl border border-[#164E4A]/15 bg-[#164E4A] p-6 text-white sm:p-8">
            <div>
              <div className="inline-flex items-center gap-2 rounded-lg bg-white/10 px-2.5 py-1 text-xs font-semibold text-[#E6A23C]">
                <ShieldCheck className="h-3.5 w-3.5" />
                Trust & Simplicity
              </div>
              <h3 className="mt-4 text-xl font-bold">
                Simple enough for day one. Smart enough to grow your margins.
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#E5F0E9]/90">
                Every voice command shows a clear confirmation card before updating
                your records—so you stay 100% in control of your numbers.
              </p>

              <div className="mt-6 space-y-3">
                <div className="flex items-start gap-3 rounded-xl bg-white/10 p-3.5">
                  <BarChart3 className="mt-0.5 h-5 w-5 shrink-0 text-[#E6A23C]" />
                  <div>
                    <p className="text-sm font-semibold">Actionable insights</p>
                    <p className="text-xs text-[#E5F0E9]/85">
                      “Your cotton sarees are selling 20% faster this week. Consider
                      checking your remaining stock.”
                    </p>
                  </div>
                </div>
                <div className="flex items-start gap-3 rounded-xl bg-white/10 p-3.5">
                  <Clock className="mt-0.5 h-5 w-5 shrink-0 text-[#E6A23C]" />
                  <div>
                    <p className="text-sm font-semibold">Save 45+ minutes daily</p>
                    <p className="text-xs text-[#E5F0E9]/85">
                      Replace late-night paper tallying with instant voice entries.
                    </p>
                  </div>
                </div>
              </div>
            </div>

            <div className="mt-6 flex flex-wrap gap-3">
              <DemoAccessButton className="inline-flex h-10 items-center gap-2 rounded-xl bg-[#E6A23C] px-5 text-sm font-semibold text-[#20332F] hover:bg-[#d8932d] transition-colors" label="Get a Demo" />
              <Link
                href="/signup"
                className="inline-flex h-10 items-center rounded-xl border border-white/25 px-5 text-sm font-medium text-white hover:bg-white/10 transition-colors"
              >
                Create Account (Demo)
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[#E7E9E3] bg-white py-8">
        <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-4 px-4 sm:flex-row sm:items-center sm:px-6 lg:px-8">
          <BrandLogo size="sm" subtitle="Your business. Your language. Your voice." />
          <div className="flex flex-wrap items-center gap-5 text-xs font-medium text-[#718078]">
            <Link href="/login" className="hover:text-[#164E4A]">
              Sign in
            </Link>
            <Link href="/onboarding" className="hover:text-[#164E4A]">
              Onboarding
            </Link>
            <Link href="/login" className="hover:text-[#164E4A]">
              Login
            </Link>
            <Link href="/signup" className="hover:text-[#164E4A]">
              Sign Up
            </Link>
          </div>
          <p className="text-xs text-[#718078]">
            Interactive Frontend Prototype • Sample INR Data
          </p>
        </div>
      </footer>
    </div>
  );
}
