'use client';

import React, { useState } from 'react';
import {
  Save,
  Globe,
  Bell,
  HelpCircle,
  Server,
  RotateCcw,
  CheckCircle2,
  XCircle,
} from 'lucide-react';
import { useBusinessStore } from '@/hooks/useBusinessStore';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { BUSINESS_CATEGORY_LABELS, LANGUAGE_OPTIONS } from '@/lib/i18n';
import { BusinessCategory, LanguageCode } from '@/types';
import { API_BASE_URL, checkBackendHealth } from '@/services/api';

export default function SettingsPage() {
  const {
    activeBusiness,
    language,
    notifications,
    updateBusinessProfile,
    setLanguage,
    updateNotificationSettings,
    resetDemoData,
    isDemoSession,
  } = useBusinessStore();

  const [name, setName] = useState(activeBusiness.name);
  const [ownerName, setOwnerName] = useState(activeBusiness.ownerName);
  const [category, setCategory] = useState<BusinessCategory>(
    activeBusiness.category
  );
  const [location, setLocation] = useState(activeBusiness.location);
  const [contactPhone, setContactPhone] = useState(activeBusiness.contactPhone);
  const [gstNumber, setGstNumber] = useState(activeBusiness.gstNumber || '');

  const [backendStatus, setBackendStatus] = useState<
    'idle' | 'checking' | 'online' | 'offline'
  >('idle');

  const handleSaveProfile = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !ownerName.trim()) return;
    updateBusinessProfile({
      name: name.trim(),
      ownerName: ownerName.trim(),
      category,
      location: location.trim(),
      contactPhone: contactPhone.trim(),
      gstNumber: gstNumber.trim() || undefined,
    });
  };

  const handleCheckBackend = async () => {
    setBackendStatus('checking');
    const result = await checkBackendHealth();
    setBackendStatus(result.reachable ? 'online' : 'offline');
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#20332F]">
          Settings
        </h1>
        <p className="mt-1 text-sm text-[#718078]">
          Configure your business profile, regional voice language, alerts, and
          prototype preferences.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Column: Business Profile & Category */}
        <div className="space-y-6 lg:col-span-7">
          <Card>
            <h2 className="text-base font-semibold text-[#20332F]">
              Business Profile & Category
            </h2>
            <p className="mt-0.5 text-xs text-[#718078]">
              Adapts labels, greetings, and sample context across Vyapaar Saathi
            </p>

            <form onSubmit={handleSaveProfile} className="mt-5 space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="set-biz-name"
                    className="block text-xs font-semibold text-[#20332F]"
                  >
                    Business Name
                  </label>
                  <input
                    id="set-biz-name"
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="set-owner"
                    className="block text-xs font-semibold text-[#20332F]"
                  >
                    Owner Name
                  </label>
                  <input
                    id="set-owner"
                    type="text"
                    value={ownerName}
                    onChange={(e) => setOwnerName(e.target.value)}
                    className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="set-category"
                    className="block text-xs font-semibold text-[#20332F]"
                  >
                    Business Category
                  </label>
                  <select
                    id="set-category"
                    value={category}
                    onChange={(e) =>
                      setCategory(e.target.value as BusinessCategory)
                    }
                    className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                  >
                    {(
                      Object.keys(
                        BUSINESS_CATEGORY_LABELS
                      ) as BusinessCategory[]
                    ).map((key) => (
                      <option key={key} value={key}>
                        {BUSINESS_CATEGORY_LABELS[key].label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label
                    htmlFor="set-phone"
                    className="block text-xs font-semibold text-[#20332F]"
                  >
                    Business Contact
                  </label>
                  <input
                    id="set-phone"
                    type="text"
                    value={contactPhone}
                    onChange={(e) => setContactPhone(e.target.value)}
                    className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="set-location"
                    className="block text-xs font-semibold text-[#20332F]"
                  >
                    Location
                  </label>
                  <input
                    id="set-location"
                    type="text"
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="set-gst"
                    className="block text-xs font-semibold text-[#20332F]"
                  >
                    GSTIN (Optional)
                  </label>
                  <input
                    id="set-gst"
                    type="text"
                    value={gstNumber}
                    onChange={(e) => setGstNumber(e.target.value)}
                    placeholder="Optional"
                    className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-white px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                  />
                </div>
              </div>

              <div className="pt-2">
                <Button type="submit">
                  <Save className="h-4 w-4" />
                  Save Business Profile
                </Button>
              </div>
            </form>
          </Card>

          {/* Preferred Language */}
          <Card>
            <div className="flex items-center gap-2">
              <Globe className="h-4 w-4 text-[#164E4A]" />
              <h2 className="text-base font-semibold text-[#20332F]">
                Preferred Voice & Display Language
              </h2>
            </div>
            <p className="mt-0.5 text-xs text-[#718078]">
              Select the default language for Voice Assistant prompts
            </p>
            <div className="mt-4 grid gap-3 sm:grid-cols-3">
              {LANGUAGE_OPTIONS.map((opt) => {
                const selected = language === opt.code;
                return (
                  <button
                    key={opt.code}
                    type="button"
                    onClick={() => setLanguage(opt.code as LanguageCode)}
                    className={`rounded-xl border p-3 text-left transition-colors cursor-pointer ${
                      selected
                        ? 'border-[#164E4A] bg-[#E5F0E9]/70'
                        : 'border-[#E7E9E3] bg-[#F8F7F2]/50 hover:bg-[#F8F7F2]'
                    }`}
                  >
                    <p className="text-sm font-bold text-[#20332F]">
                      {opt.nativeName}
                    </p>
                    <p className="text-xs text-[#718078]">{opt.name}</p>
                  </button>
                );
              })}
            </div>
          </Card>
        </div>

        {/* Right Column: Notifications, Account/API, Help */}
        <div className="space-y-6 lg:col-span-5">
          <Card>
            <div className="flex items-center gap-2">
              <Bell className="h-4 w-4 text-[#164E4A]" />
              <h2 className="text-base font-semibold text-[#20332F]">
                Notification Preferences
              </h2>
            </div>
            <div className="mt-4 space-y-3">
              {[
                {
                  key: 'lowStockAlerts' as const,
                  title: 'Low-stock alerts',
                  desc: 'Notify when items drop below threshold',
                },
                {
                  key: 'dailyVoiceSummary' as const,
                  title: 'Evening voice summary',
                  desc: 'Spoken recap of daily sales & profit',
                },
                {
                  key: 'pendingPaymentReminders' as const,
                  title: 'Pending payment reminders',
                  desc: 'Highlight overdue customer credit',
                },
                {
                  key: 'whatsappDigest' as const,
                  title: 'WhatsApp daily digest (Planned)',
                  desc: 'Phase 2 integration preview',
                },
              ].map((item) => {
                const enabled = notifications[item.key];
                return (
                  <div
                    key={item.key}
                    className="flex items-center justify-between gap-3 rounded-xl border border-[#E7E9E3] bg-[#F8F7F2]/50 px-3.5 py-2.5"
                  >
                    <div>
                      <p className="text-xs font-semibold text-[#20332F]">
                        {item.title}
                      </p>
                      <p className="text-[11px] text-[#718078]">{item.desc}</p>
                    </div>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={enabled}
                      onClick={() =>
                        updateNotificationSettings({ [item.key]: !enabled })
                      }
                      className={`relative h-6 w-11 shrink-0 rounded-full transition-colors cursor-pointer ${
                        enabled ? 'bg-[#164E4A]' : 'bg-[#E7E9E3]'
                      }`}
                    >
                      <span
                        className={`block h-5 w-5 translate-y-0.5 rounded-full bg-white shadow-xs transition-transform ${
                          enabled ? 'translate-x-5' : 'translate-x-0.5'
                        }`}
                      />
                    </button>
                  </div>
                );
              })}
            </div>
          </Card>

          <Card>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Server className="h-4 w-4 text-[#164E4A]" />
                <h2 className="text-base font-semibold text-[#20332F]">
                  Account & Backend Readiness
                </h2>
              </div>
              <Badge variant="neutral">FastAPI Ready</Badge>
            </div>
            <p className="mt-1.5 text-xs text-[#718078]">
              Configured API target:{' '}
              <code className="rounded bg-[#F8F7F2] px-1.5 py-0.5 font-mono text-[11px] text-[#20332F]">
                {API_BASE_URL}
              </code>
            </p>

            <div className="mt-4 flex flex-wrap items-center gap-2.5">
              <Button
                variant="outline"
                size="sm"
                onClick={handleCheckBackend}
                disabled={backendStatus === 'checking'}
              >
                {backendStatus === 'checking'
                  ? 'Checking /health...'
                  : 'Test Backend /health'}
              </Button>
              {isDemoSession && (
                <Button variant="outline" size="sm" onClick={resetDemoData}>
                  <RotateCcw className="h-3.5 w-3.5" />
                  Start Fresh Demo
                </Button>
              )}
            </div>
            {isDemoSession && (
              <p className="mt-2 text-[11px] text-[#718078]">
                Starts a new isolated sample business; it does not change any registered account.
              </p>
            )}

            {backendStatus === 'online' && (
              <p className="mt-3 flex items-center gap-1.5 text-xs font-medium text-[#36845B]">
                <CheckCircle2 className="h-4 w-4" />
                FastAPI backend responded healthy at {API_BASE_URL}/health.
              </p>
            )}
            {backendStatus === 'offline' && (
              <p className="mt-3 flex items-center gap-1.5 text-xs text-[#718078]">
                <XCircle className="h-4 w-4 text-[#D99A38]" />
                Backend server is not currently running on {API_BASE_URL}.
                Live business records will be available when the backend reconnects.
              </p>
            )}
          </Card>

          <Card>
            <div className="flex items-center gap-2">
              <HelpCircle className="h-4 w-4 text-[#164E4A]" />
              <h2 className="text-base font-semibold text-[#20332F]">
                Help & Support
              </h2>
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-[#718078]">
              Need help setting up categories or testing voice prompts? Use the
              Voice Assistant page to try phrases like “Show my low-stock
              products.” Start a fresh demo session from this page when needed.
            </p>
          </Card>
        </div>
      </div>
    </div>
  );
}
