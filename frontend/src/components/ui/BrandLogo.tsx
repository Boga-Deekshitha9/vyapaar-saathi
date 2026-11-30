import React from 'react';

interface BrandLogoProps {
  size?: 'sm' | 'md' | 'lg';
  showText?: boolean;
  subtitle?: string;
}

export function BrandLogo({
  size = 'md',
  showText = true,
  subtitle,
}: BrandLogoProps) {
  const boxSize =
    size === 'sm' ? 'h-8 w-8' : size === 'lg' ? 'h-11 w-11' : 'h-9 w-9';

  return (
    <div className="inline-flex items-center gap-2.5">
      <div
        className={`${boxSize} flex shrink-0 items-center justify-center rounded-xl bg-[#164E4A] shadow-sm ring-1 ring-[#164E4A]/10`}
        aria-hidden="true"
      >
        <svg
          viewBox="0 0 32 32"
          fill="none"
          className="h-5 w-5"
          xmlns="http://www.w3.org/2000/svg"
        >
          <rect x="6" y="13" width="2.5" height="6" rx="1.25" fill="#E5F0E9" />
          <rect x="11" y="9" width="2.5" height="14" rx="1.25" fill="#FFFFFF" />
          <rect x="16" y="6" width="2.5" height="20" rx="1.25" fill="#E6A23C" />
          <rect x="21" y="10" width="2.5" height="12" rx="1.25" fill="#FFFFFF" />
          <rect x="25.5" y="13.5" width="2" height="5" rx="1" fill="#E5F0E9" />
        </svg>
      </div>
      {showText && (
        <div className="leading-tight">
          <span
            className={`block font-bold tracking-tight text-[#20332F] ${
              size === 'lg' ? 'text-xl' : size === 'sm' ? 'text-sm' : 'text-base'
            }`}
          >
            Vyapaar Saathi
          </span>
          {subtitle && (
            <span className="block text-[11px] font-medium text-[#718078]">
              {subtitle}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
