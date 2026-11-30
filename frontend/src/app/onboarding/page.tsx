
'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Mic,
  Store,
  Languages,
  MapPin,
  Shirt,
  Sparkles,
  ShoppingBasket,
  Gem,
  Scissors,
  Palette,
  Utensils,
  Package,
} from 'lucide-react';

import { BrandLogo } from '@/components/ui/BrandLogo';
import { Button } from '@/components/ui/Button';
import { useBusinessStore } from '@/hooks/useBusinessStore';
import { BUSINESS_CATEGORY_LABELS, LANGUAGE_OPTIONS } from '@/lib/i18n';
import { BusinessCategory, LanguageCode } from '@/types';
import { createMyBusiness, getToken } from '@/services/auth';

const CATEGORY_ICONS: Record<
  BusinessCategory,
  React.ComponentType<{ className?: string }>
> = {
  saree: Shirt,
  boutique: Sparkles,
  grocery: ShoppingBasket,
  jewellery: Gem,
  tailoring: Scissors,
  handicrafts: Palette,
  food: Utensils,
  other: Package,
};

const TOTAL_STEPS = 6;

export default function OnboardingPage() {
  const router = useRouter();
  const { pushToast } = useBusinessStore();

  const [step, setStep] = useState(1);
  const [businessName, setBusinessName] = useState('Lakshmi Saree Collections');
  const [category, setCategory] = useState<BusinessCategory>('saree');
  const [language, setLanguage] = useState<LanguageCode>('te');
  const [ownerName, setOwnerName] = useState('');
  const [location, setLocation] = useState('');
  const [contactPhone, setContactPhone] = useState('');

  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      router.replace('/login');
    }
  }, [router]);

  const handleNext = async () => {
    setError('');

    // Step 2: Validate business name
    if (step === 2 && !businessName.trim()) {
      setError('Please enter your shop or business name.');
      return;
    }

    // Step 5: Validate and save business to backend
    if (step === 5) {
      if (
        !ownerName.trim() ||
        !location.trim() ||
        !contactPhone.trim()
      ) {
        setError(
          'Please fill in owner name, location, and contact number.'
        );
        return;
      }

      setIsSubmitting(true);

      try {
        const locationParts = location.split(',');

        const city = locationParts[0]?.trim() || '';
        const state = locationParts.slice(1).join(',').trim();

        // Create the business in PostgreSQL through FastAPI.
        const business = await createMyBusiness({
          business_name: businessName.trim(),
          business_type: BUSINESS_CATEGORY_LABELS[category].label,
          contact_name: ownerName.trim(),
          phone: contactPhone.trim(),
          city,
          ...(state ? { state } : {}),
          preferred_language: language,
          currency: 'INR',
        });

        // createMyBusiness also saves the returned business object
        // and its real numeric ID in localStorage.

        pushToast({
          title: 'Business created successfully!',
          description: `${business.business_name} is now connected to your account.`,
          variant: 'success',
        });

        setStep(6);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : 'Unable to save your business. Please try again.'
        );
      } finally {
        setIsSubmitting(false);
      }

      return;
    }

    // Move to the next step
    setStep((current) => Math.min(TOTAL_STEPS, current + 1));
  };

  const handleBack = () => {
    if (isSubmitting) return;

    setError('');
    setStep((current) => Math.max(1, current - 1));
  };

  return (
    <div className="min-h-screen bg-[#F8F7F2] py-8 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-2xl">

        {/* Header */}
        <div className="flex items-center justify-between">
          <Link href="/">
            <BrandLogo subtitle="Guided Business Setup" />
          </Link>

          <span className="text-xs font-medium text-[#718078]">
            Business Setup
          </span>
        </div>

        {/* Progress Bar */}
        <div className="mt-8">
          <div className="flex items-center justify-between text-xs font-medium text-[#718078]">
            <span>
              Step {step} of {TOTAL_STEPS}
            </span>
            <span>
              {Math.round((step / TOTAL_STEPS) * 100)}% complete
            </span>
          </div>

          <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-[#E7E9E3]">
            <div
              className="h-full rounded-full bg-[#164E4A] transition-all duration-300"
              style={{
                width: `${(step / TOTAL_STEPS) * 100}%`,
              }}
            />
          </div>
        </div>

        {/* Step Card */}
        <div className="mt-6 rounded-2xl border border-[#E7E9E3] bg-white p-6 shadow-sm sm:p-8">

          {/* STEP 1: Welcome */}
          {step === 1 && (
            <div>
              <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-[#E5F0E9] text-[#164E4A]">
                <Mic className="h-6 w-6" />
              </div>

              <h1 className="mt-5 text-2xl font-bold text-[#20332F]">
                Welcome to Vyapaar Saathi
              </h1>

              <p className="mt-2 text-sm leading-relaxed text-[#718078]">
                We help you track daily sales, inventory, expenses, and
                customer dues simply by speaking in your preferred language.
                Let&apos;s take a minute to personalize your workspace.
              </p>

              <div className="mt-6 grid gap-3 sm:grid-cols-3">
                <div className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] p-3.5">
                  <p className="text-xs font-semibold text-[#164E4A]">
                    Easy Setup
                  </p>
                  <p className="mt-1 text-xs text-[#718078]">
                    Just tell us your shop name and category.
                  </p>
                </div>

                <div className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] p-3.5">
                  <p className="text-xs font-semibold text-[#164E4A]">
                    Regional Voice
                  </p>
                  <p className="mt-1 text-xs text-[#718078]">
                    Works in Telugu, Hindi and English.
                  </p>
                </div>

                <div className="rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] p-3.5">
                  <p className="text-xs font-semibold text-[#164E4A]">
                    Clear Profit
                  </p>
                  <p className="mt-1 text-xs text-[#718078]">
                    Always see real profit in INR.
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* STEP 2: Business Name */}
          {step === 2 && (
            <div>
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#E5F0E9] text-[#164E4A]">
                <Store className="h-5 w-5" />
              </div>

              <h2 className="mt-4 text-xl font-bold text-[#20332F]">
                What is your business name?
              </h2>

              <p className="mt-1 text-sm text-[#718078]">
                This appears on your dashboard, invoices, and daily summaries.
              </p>

              <div className="mt-5">
                <label
                  htmlFor="onboarding-biz-name"
                  className="block text-xs font-semibold text-[#20332F]"
                >
                  Business or Shop Name
                </label>

                <input
                  id="onboarding-biz-name"
                  type="text"
                  value={businessName}
                  onChange={(e) => setBusinessName(e.target.value)}
                  placeholder="e.g., Lakshmi Saree Collections"
                  className="mt-2 h-11 w-full rounded-xl border border-[#E7E9E3] bg-[#F8F7F2]/50 px-4 text-base text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
                />
              </div>

              <div className="mt-4 flex flex-wrap gap-2">
                {[
                  'Lakshmi Saree Collections',
                  'Annapurna Home Foods',
                  'Sri Sai Kirana Store',
                  'Meera Tailoring Studio',
                ].map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => setBusinessName(preset)}
                    className="rounded-lg border border-[#E7E9E3] bg-[#F8F7F2] px-3 py-1.5 text-xs font-medium text-[#20332F] hover:border-[#164E4A]/40"
                  >
                    {preset}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* STEP 3: Business Category */}
          {step === 3 && (
            <div>
              <h2 className="text-xl font-bold text-[#20332F]">
                What kind of business do you run?
              </h2>

              <p className="mt-1 text-sm text-[#718078]">
                Vyapaar Saathi adapts product units, stock alerts, and voice
                examples to match your business.
              </p>

              <div className="mt-5 grid gap-3 sm:grid-cols-2">
                {(Object.keys(
                  BUSINESS_CATEGORY_LABELS
                ) as BusinessCategory[]).map((key) => {
                  const Icon = CATEGORY_ICONS[key];
                  const item = BUSINESS_CATEGORY_LABELS[key];
                  const selected = category === key;

                  return (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setCategory(key)}
                      className={`flex items-start gap-3 rounded-xl border p-3.5 text-left transition-colors ${
                        selected
                          ? 'border-[#164E4A] bg-[#E5F0E9]/70'
                          : 'border-[#E7E9E3] bg-white hover:bg-[#F8F7F2]'
                      }`}
                    >
                      <div
                        className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${
                          selected
                            ? 'bg-[#164E4A] text-white'
                            : 'bg-[#F8F7F2] text-[#164E4A]'
                        }`}
                      >
                        <Icon className="h-4 w-4" />
                      </div>

                      <div>
                        <p className="text-sm font-semibold text-[#20332F]">
                          {item.label}
                        </p>
                        <p className="mt-0.5 text-xs text-[#718078]">
                          {item.description}
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* STEP 4: Preferred Language */}
          {step === 4 && (
            <div>
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#E5F0E9] text-[#164E4A]">
                <Languages className="h-5 w-5" />
              </div>

              <h2 className="mt-4 text-xl font-bold text-[#20332F]">
                Choose your preferred voice language
              </h2>

              <p className="mt-1 text-sm text-[#718078]">
                You can switch languages anytime from the top header or settings.
              </p>

              <div className="mt-5 space-y-3">
                {LANGUAGE_OPTIONS.map((opt) => {
                  const selected = language === opt.code;

                  return (
                    <button
                      key={opt.code}
                      type="button"
                      onClick={() => setLanguage(opt.code)}
                      className={`flex w-full items-center justify-between rounded-xl border p-4 text-left transition-colors ${
                        selected
                          ? 'border-[#164E4A] bg-[#E5F0E9]/70'
                          : 'border-[#E7E9E3] bg-white hover:bg-[#F8F7F2]'
                      }`}
                    >
                      <div>
                        <p className="text-base font-bold text-[#20332F]">
                          {opt.nativeName}
                        </p>
                        <p className="text-xs text-[#718078]">
                          {opt.name} ({opt.speechLocale})
                        </p>
                      </div>

                      <span
                        className={`flex h-6 w-6 items-center justify-center rounded-full border ${
                          selected
                            ? 'border-[#164E4A] bg-[#164E4A] text-white'
                            : 'border-[#E7E9E3]'
                        }`}
                      >
                        {selected && (
                          <CheckCircle2 className="h-4 w-4" />
                        )}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* STEP 5: Business Details */}
          {step === 5 && (
            <div>
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#E5F0E9] text-[#164E4A]">
                <MapPin className="h-5 w-5" />
              </div>

              <h2 className="mt-4 text-xl font-bold text-[#20332F]">
                Confirm your business details
              </h2>

              <p className="mt-1 text-sm text-[#718078]">
                Used to personalize greetings and customer receipts.
              </p>

              <div className="mt-5 grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="ob-owner"
                    className="block text-xs font-semibold text-[#20332F]"
                  >
                    Owner Name
                  </label>

                  <input
                    id="ob-owner"
                    type="text"
                    value={ownerName}
                    onChange={(e) => setOwnerName(e.target.value)}
                    placeholder="Enter owner name"
                    className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/50 px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="ob-currency"
                    className="block text-xs font-semibold text-[#20332F]"
                  >
                    Currency
                  </label>

                  <input
                    id="ob-currency"
                    type="text"
                    value="INR (₹ Indian Rupee)"
                    disabled
                    className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2] px-3 text-sm text-[#718078]"
                  />
                </div>

                <div>
                  <label
                    htmlFor="ob-location"
                    className="block text-xs font-semibold text-[#20332F]"
                  >
                    City / Area Location
                  </label>

                  <input
                    id="ob-location"
                    type="text"
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    placeholder="e.g., Hyderabad, Telangana"
                    className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/50 px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="ob-phone"
                    className="block text-xs font-semibold text-[#20332F]"
                  >
                    Business Contact Number
                  </label>

                  <input
                    id="ob-phone"
                    type="tel"
                    value={contactPhone}
                    onChange={(e) => setContactPhone(e.target.value)}
                    placeholder="+91 98765 43210"
                    className="mt-1.5 h-10 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/50 px-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
                  />
                </div>
              </div>
            </div>
          )}

          {/* STEP 6: Completion */}
          {step === 6 && (
            <div className="py-4 text-center">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[#E5F0E9] text-[#36845B]">
                <CheckCircle2 className="h-8 w-8" />
              </div>

              <h2 className="mt-4 text-2xl font-bold text-[#20332F]">
                {businessName} is ready!
              </h2>

              <p className="mx-auto mt-2 max-w-md text-sm text-[#718078]">
                Welcome, {ownerName}. Your business has been saved.
                Your workspace is configured in{' '}
                {LANGUAGE_OPTIONS.find(
                  (item) => item.code === language
                )?.name}{' '}
                with INR currency.
              </p>

              <div className="mx-auto mt-6 max-w-sm space-y-1.5 rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] p-4 text-left text-xs">
                <div className="flex justify-between gap-3">
                  <span className="text-[#718078]">Business</span>
                  <span className="text-right font-semibold text-[#20332F]">
                    {businessName}
                  </span>
                </div>

                <div className="flex justify-between gap-3">
                  <span className="text-[#718078]">Category</span>
                  <span className="text-right font-semibold text-[#20332F]">
                    {BUSINESS_CATEGORY_LABELS[category].label}
                  </span>
                </div>

                <div className="flex justify-between gap-3">
                  <span className="text-[#718078]">Language</span>
                  <span className="text-right font-semibold text-[#20332F]">
                    {
                      LANGUAGE_OPTIONS.find(
                        (item) => item.code === language
                      )?.nativeName
                    }
                  </span>
                </div>

                <div className="flex justify-between gap-3">
                  <span className="text-[#718078]">Location</span>
                  <span className="text-right font-semibold text-[#20332F]">
                    {location}
                  </span>
                </div>

                <div className="flex justify-between gap-3">
                  <span className="text-[#718078]">Contact</span>
                  <span className="text-right font-semibold text-[#20332F]">
                    {contactPhone}
                  </span>
                </div>
              </div>

              <div className="mt-7 flex flex-wrap justify-center gap-3">
                <Button
                  size="lg"
                  onClick={() => router.push('/dashboard/voice')}
                >
                  <Mic className="h-4 w-4 text-[#E6A23C]" />
                  Start with Voice Assistant
                </Button>

                <Button
                  variant="outline"
                  size="lg"
                  onClick={() => router.push('/dashboard')}
                >
                  Go to Main Dashboard
                </Button>
              </div>
            </div>
          )}

          {/* Error Message */}
          {error && (
            <p
              role="alert"
              className="mt-4 text-xs font-medium text-[#C85B52]"
            >
              {error}
            </p>
          )}

          {/* Navigation Footer */}
          {step < TOTAL_STEPS && (
            <div className="mt-8 flex items-center justify-between border-t border-[#E7E9E3] pt-5">
              <Button
                variant="outline"
                onClick={handleBack}
                disabled={step === 1 || isSubmitting}
              >
                <ArrowLeft className="h-4 w-4" />
                Back
              </Button>

              <Button
                onClick={handleNext}
                disabled={isSubmitting}
              >
                {isSubmitting
                  ? 'Saving Business...'
                  : step === 5
                    ? 'Complete Setup'
                    : 'Continue'}

                {!isSubmitting && (
                  <ArrowRight className="h-4 w-4" />
                )}
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
