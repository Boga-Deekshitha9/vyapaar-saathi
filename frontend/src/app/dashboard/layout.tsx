'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { getToken, getActiveBusiness, getCurrentUser, getMyBusinesses, saveActiveBusiness } from '@/services/auth';
import { AppShell } from '@/components/layout/AppShell';

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    const verifySession = async () => {
      const token = getToken();
      if (!token) {
        router.replace('/login');
        return;
      }

      try {
        await getCurrentUser();
        const savedBusiness = getActiveBusiness();
        let business = savedBusiness;
        if (business) {
          const businesses = await getMyBusinesses();
          business = businesses.find((item) => item.id === business?.id && item.is_active) || null;
          if (!business) {
            router.replace('/onboarding');
            return;
          }
        } else {
          const businesses = await getMyBusinesses();
          business = businesses.find((item) => item.is_active) || null;
          if (!business) {
            router.replace('/onboarding');
            return;
          }
        }
        saveActiveBusiness(business);
        setChecked(true);
      } catch {
        router.replace('/login');
      }
    };
    void verifySession();
  }, [router]);

  if (!checked) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F8F7F2]">
        <div className="flex flex-col items-center gap-3">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-[#164E4A] border-t-transparent" />
          <p className="text-sm text-[#718078]">Loading workspace…</p>
        </div>
      </div>
    );
  }

  return <AppShell>{children}</AppShell>;
}
