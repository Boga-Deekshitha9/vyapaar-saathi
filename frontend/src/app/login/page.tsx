
'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, Lock, Mail } from 'lucide-react';
import { BrandLogo } from '@/components/ui/BrandLogo';
import { Button } from '@/components/ui/Button';
import { DemoAccessButton } from '@/components/DemoAccessButton';
import { useBusinessStore } from '@/hooks/useBusinessStore';
import {
  getMyBusinesses,
  loginUser,
  saveActiveBusiness,
} from '@/services/auth';

export default function LoginPage() {
  const router = useRouter();
  const { pushToast } = useBusinessStore();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (!email.trim() || !password) {
      setError('Please enter your email address and password.');
      return;
    }

    setSubmitting(true);

    try {
      await loginUser(email.trim().toLowerCase(), password);

      const businesses = await getMyBusinesses();
      const activeBusinesses = businesses.filter((business) => business.is_active);

      if (activeBusinesses.length > 0) {
        // Save the actual backend business object and numeric ID.
        saveActiveBusiness(activeBusinesses[0]);

        pushToast({
          title: 'Welcome back!',
          description: `Opening ${activeBusinesses[0].business_name}.`,
          variant: 'success',
        });

        router.push('/dashboard');
      } else {
        pushToast({
          title: 'Login successful',
          description: 'Please complete your business setup.',
          variant: 'success',
        });

        router.push('/onboarding');
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to sign in. Please check your details and try again.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F8F7F2] flex flex-col justify-center py-10 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto w-full max-w-md">
        <div className="flex justify-center">
          <Link href="/">
            <BrandLogo size="lg" subtitle="Your business. Your voice." />
          </Link>
        </div>

        <div className="mt-7 rounded-2xl border border-[#E7E9E3] bg-white p-6 shadow-sm sm:p-8">
          <div className="mb-5">
            <h1 className="text-xl font-bold text-[#20332F]">
              Welcome back to Vyapaar Saathi
            </h1>
            <p className="mt-1 text-sm text-[#718078]">
              Sign in to manage your daily sales, stock and customer dues.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="login-email" className="block text-xs font-semibold text-[#20332F]">
                Email address
              </label>
              <div className="relative mt-1.5">
                <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#718078]" />
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="h-10 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/50 pl-9 pr-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
                  required
                />
              </div>
            </div>

            <div>
              <label htmlFor="login-password" className="block text-xs font-semibold text-[#20332F]">
                Password
              </label>
              <div className="relative mt-1.5">
                <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#718078]" />
                <input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="h-10 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/50 pl-9 pr-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
                  required
                />
              </div>
            </div>

            {error && (
              <p role="alert" className="text-xs font-medium text-[#C85B52]">
                {error}
              </p>
            )}

            <Button type="submit" fullWidth size="lg" disabled={submitting}>
              {submitting ? 'Signing in...' : 'Sign in to Workspace'}
              {!submitting && <ArrowRight className="h-4 w-4" />}
            </Button>
          </form>

          <div className="mt-4 border-t border-[#E7E9E3] pt-4">
            <DemoAccessButton className="inline-flex h-10 w-full items-center justify-center gap-2 rounded-lg border border-[#164E4A]/25 bg-[#E5F0E9] px-4 text-sm font-semibold text-[#164E4A] hover:bg-[#d9eae0] transition-colors" />
            <p className="mt-1 text-center text-xs text-[#718078]">
              Opens a separate sample business; no registration needed.
            </p>
          </div>

          <p className="mt-6 text-center text-xs text-[#718078]">
            New to Vyapaar Saathi?{' '}
            <Link href="/signup" className="font-semibold text-[#164E4A] hover:underline">
              Create an account
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
