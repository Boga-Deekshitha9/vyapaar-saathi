
'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, User, Phone, Lock, Mail } from 'lucide-react';
import { BrandLogo } from '@/components/ui/BrandLogo';
import { Button } from '@/components/ui/Button';
import { useBusinessStore } from '@/hooks/useBusinessStore';
import { loginUser, registerUser } from '@/services/auth';

export default function SignupPage() {
  const router = useRouter();
  const { pushToast } = useBusinessStore();

  const [ownerName, setOwnerName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (!ownerName.trim() || !email.trim() || !password) {
      setError('Please enter your name, email address, and password.');
      return;
    }

    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      setError('Password must contain at least 8 characters, including a letter and a number.');
      return;
    }

    setSubmitting(true);

    try {
      await registerUser({
        name: ownerName.trim(),
        email: email.trim().toLowerCase(),
        password,
        ...(phone.trim() ? { phone: phone.trim() } : {}),
      });

      // Registration returns the user profile, so log in to obtain the JWT.
      await loginUser(email.trim().toLowerCase(), password);

      pushToast({
        title: 'Account created successfully',
        description: 'Now let us set up your business.',
        variant: 'success',
      });

      router.push('/onboarding');
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to create your account. Please try again.'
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
              Create your Vyapaar Saathi account
            </h1>
            <p className="mt-1 text-sm text-[#718078]">
              Create your account and set up your business workspace.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="signup-name" className="block text-xs font-semibold text-[#20332F]">
                Your full name
              </label>
              <div className="relative mt-1.5">
                <User className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#718078]" />
                <input
                  id="signup-name"
                  type="text"
                  autoComplete="name"
                  value={ownerName}
                  onChange={(e) => setOwnerName(e.target.value)}
                  placeholder="Enter your full name"
                  className="h-10 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/50 pl-9 pr-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
                  required
                />
              </div>
            </div>

            <div>
              <label htmlFor="signup-email" className="block text-xs font-semibold text-[#20332F]">
                Email address
              </label>
              <div className="relative mt-1.5">
                <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#718078]" />
                <input
                  id="signup-email"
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
              <label htmlFor="signup-phone" className="block text-xs font-semibold text-[#20332F]">
                Mobile number (optional)
              </label>
              <div className="relative mt-1.5">
                <Phone className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#718078]" />
                <input
                  id="signup-phone"
                  type="tel"
                  autoComplete="tel"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+91 98765 43210"
                  className="h-10 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/50 pl-9 pr-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label htmlFor="signup-password" className="block text-xs font-semibold text-[#20332F]">
                Create password
              </label>
              <div className="relative mt-1.5">
                <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#718078]" />
                <input
                  id="signup-password"
                  type="password"
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="At least 8 characters"
                  className="h-10 w-full rounded-lg border border-[#E7E9E3] bg-[#F8F7F2]/50 pl-9 pr-3 text-sm text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
                  required
                />
              </div>
              <p className="mt-1 text-[11px] text-[#718078]">
                Include at least one letter and one number.
              </p>
            </div>

            {error && (
              <p role="alert" className="text-xs font-medium text-[#C85B52]">
                {error}
              </p>
            )}

            <Button type="submit" fullWidth size="lg" disabled={submitting}>
              {submitting ? 'Creating account...' : 'Create Account'}
              {!submitting && <ArrowRight className="h-4 w-4" />}
            </Button>
          </form>

          <p className="mt-6 text-center text-xs text-[#718078]">
            Already have an account?{' '}
            <Link href="/login" className="font-semibold text-[#164E4A] hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
