'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { ArrowRight, LoaderCircle } from 'lucide-react';
import {
  clearAuth,
  getMyBusinesses,
  saveActiveBusiness,
  startDemoSession,
} from '@/services/auth';

interface DemoAccessButtonProps {
  className: string;
  label?: string;
}

export function DemoAccessButton({
  className,
  label = 'Get a Demo',
}: DemoAccessButtonProps) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleStartDemo = async () => {
    if (loading) return;
    setLoading(true);
    setError('');
    let sessionStarted = false;

    try {
      await startDemoSession();
      sessionStarted = true;
      const businesses = await getMyBusinesses();
      const demoBusiness = businesses.find((business) => business.is_active);
      if (!demoBusiness) {
        throw new Error('The demo session was created but has no active business.');
      }
      saveActiveBusiness(demoBusiness);
      router.push('/dashboard');
    } catch (err) {
      if (sessionStarted) clearAuth();
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to start the demo. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <span className="inline-flex flex-col items-start">
      <button
        type="button"
        onClick={() => void handleStartDemo()}
        disabled={loading}
        className={`${className} disabled:cursor-wait disabled:opacity-70`}
      >
        {loading ? (
          <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
        ) : null}
        {loading ? 'Preparing demo…' : label}
        {!loading && <ArrowRight className="h-4 w-4" aria-hidden="true" />}
      </button>
      {error && (
        <span role="alert" className="mt-1 max-w-xs text-xs text-[#C85B52]">
          {error}
        </span>
      )}
    </span>
  );
}
