import React from 'react';
import { LucideIcon } from 'lucide-react';

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  action?: React.ReactNode;
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[#E7E9E3] bg-[#F8F7F2]/60 px-6 py-12 text-center">
      <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-[#E5F0E9] text-[#164E4A]">
        <Icon className="h-6 w-6" />
      </div>
      <h3 className="text-base font-semibold text-[#20332F]">{title}</h3>
      <p className="mt-1 max-w-sm text-sm text-[#718078]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
