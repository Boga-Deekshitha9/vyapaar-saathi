import React from 'react';

type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'ghost' | 'saffron' | 'danger';
type ButtonSize = 'sm' | 'md' | 'lg';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    'bg-[#164E4A] text-white hover:bg-[#23766D] shadow-xs border border-transparent',
  secondary:
    'bg-[#E5F0E9] text-[#164E4A] hover:bg-[#d5e7dc] border border-[#164E4A]/10',
  outline:
    'bg-white text-[#20332F] hover:bg-[#F8F7F2] border border-[#E7E9E3]',
  ghost:
    'bg-transparent text-[#20332F] hover:bg-[#E5F0E9]/60 border border-transparent',
  saffron:
    'bg-[#E6A23C] text-[#20332F] hover:bg-[#d8932d] font-semibold border border-transparent shadow-xs',
  danger:
    'bg-[#C85B52] text-white hover:bg-[#b54c43] border border-transparent',
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: 'h-8 px-3 text-xs rounded-lg gap-1.5',
  md: 'h-10 px-4 text-sm rounded-lg gap-2',
  lg: 'h-11 px-5 text-sm rounded-xl gap-2',
};

export function Button({
  variant = 'primary',
  size = 'md',
  fullWidth = false,
  className = '',
  children,
  type = 'button',
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center font-medium transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#164E4A] disabled:pointer-events-none disabled:opacity-50 cursor-pointer ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${fullWidth ? 'w-full' : ''} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
