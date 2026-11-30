'use client';

import React from 'react';
import { CheckCircle2, AlertTriangle, XCircle, Info, X } from 'lucide-react';
import { useBusinessStore } from '@/hooks/useBusinessStore';

export function ToastContainer() {
  const { toasts, dismissToast } = useBusinessStore();

  if (toasts.length === 0) return null;

  return (
    <div
      className="fixed right-4 bottom-4 z-[60] flex w-full max-w-sm flex-col gap-2.5 pointer-events-none"
      aria-live="polite"
    >
      {toasts.map((toast) => {
        const Icon =
          toast.variant === 'success'
            ? CheckCircle2
            : toast.variant === 'warning'
            ? AlertTriangle
            : toast.variant === 'error'
            ? XCircle
            : Info;

        const accentClass =
          toast.variant === 'success'
            ? 'text-[#36845B]'
            : toast.variant === 'warning'
            ? 'text-[#D99A38]'
            : toast.variant === 'error'
            ? 'text-[#C85B52]'
            : 'text-[#164E4A]';

        return (
          <div
            key={toast.id}
            className="pointer-events-auto flex items-start gap-3 rounded-xl border border-[#E7E9E3] bg-white p-3.5 shadow-lg"
          >
            <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${accentClass}`} />
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold text-[#20332F]">{toast.title}</p>
              {toast.description && (
                <p className="mt-0.5 text-xs text-[#718078]">{toast.description}</p>
              )}
            </div>
            <button
              type="button"
              onClick={() => dismissToast(toast.id)}
              className="rounded-md p-1 text-[#718078] hover:bg-[#F8F7F2] hover:text-[#20332F] cursor-pointer"
              aria-label="Dismiss notification"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
