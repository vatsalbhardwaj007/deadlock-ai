import React from 'react';

interface BrandLogoProps {
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}

const SIZE_MAP = {
  sm: 'w-7 h-7 rounded-lg',
  md: 'w-9 h-9 rounded-xl',
  lg: 'w-14 h-14 rounded-2xl',
};

const ICON_MAP = {
  sm: 15,
  md: 19,
  lg: 28,
};

export const BrandLogo: React.FC<BrandLogoProps> = ({ size = 'md', className = '' }) => {
  const px = ICON_MAP[size];
  return (
    <div
      className={`relative flex items-center justify-center shrink-0 bg-gradient-to-br from-sky-500/20 via-indigo-500/15 to-slate-900 border border-sky-400/25 shadow-[0_0_24px_-6px_rgba(56,189,248,0.45)] ${SIZE_MAP[size]} ${className}`}
      aria-hidden="true"
    >
      <svg
        width={px}
        height={px}
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          <linearGradient id="deadlock-grad" x1="3" y1="3" x2="21" y2="21" gradientUnits="userSpaceOnUse">
            <stop stopColor="#38BDF8" />
            <stop offset="1" stopColor="#818CF8" />
          </linearGradient>
        </defs>
        <path
          d="M12 2.75L20 7.35V16.65L12 21.25L4 16.65V7.35L12 2.75Z"
          stroke="url(#deadlock-grad)"
          strokeWidth="1.6"
          strokeLinejoin="round"
        />
        <path
          d="M9.2 9.2H12.2C14.1 9.2 15.3 10.35 15.3 12C15.3 13.65 14.1 14.8 12.2 14.8H9.2V9.2Z"
          stroke="#F8FAFC"
          strokeWidth="1.6"
          strokeLinejoin="round"
        />
        <circle cx="12" cy="12" r="1.2" fill="#38BDF8" />
      </svg>
    </div>
  );
};
