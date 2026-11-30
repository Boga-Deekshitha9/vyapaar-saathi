import React from 'react';

interface CardProps {
  children: React.ReactNode;
  className?: string;
  padding?: 'none' | 'sm' | 'md' | 'lg';
}

export function Card({ children, className = '', padding = 'md' }: CardProps) {
  const padClass =
    padding === 'none'
      ? ''
      : padding === 'sm'
      ? 'p-4'
      : padding === 'lg'
      ? 'p-6'
      : 'p-5';

  return (
    <div
      className={`rounded-xl border border-[#E7E9E3] bg-white shadow-[0_1px_2px_rgba(22,78,74,0.04)] ${padClass} ${className}`}
    >
      {children}
    </div>
  );
}
