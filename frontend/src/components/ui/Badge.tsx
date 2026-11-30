import React from 'react';

type BadgeVariant = 'neutral' | 'teal' | 'success' | 'warning' | 'danger' | 'saffron';

interface BadgeProps {
  children: React.ReactNode;
  variant?: BadgeVariant;
  className?: string;
}

const BADGE_CLASSES: Record<BadgeVariant, string> = {
  neutral: 'bg-[#F8F7F2] text-[#718078] border-[#E7E9E3]',
  teal: 'bg-[#E5F0E9] text-[#164E4A] border-[#164E4A]/15',
  success: 'bg-[#E5F0E9] text-[#36845B] border-[#36845B]/20',
  warning: 'bg-[#FEF7EA] text-[#B87B1E] border-[#D99A38]/25',
  danger: 'bg-[#FDF1F0] text-[#C85B52] border-[#C85B52]/25',
  saffron: 'bg-[#FDF4E3] text-[#9E6814] border-[#E6A23C]/30',
};

export function Badge({ children, variant = 'neutral', className = '' }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium whitespace-nowrap ${BADGE_CLASSES[variant]} ${className}`}
    >
      {children}
    </span>
  );
}
