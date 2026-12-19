import React from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { X } from 'lucide-react';

export function FloralDivider({ className = '' }: { className?: string }) {
  return (
    <div className={`flex items-center justify-center gap-3 ${className}`}>
      <span className="h-px w-12 bg-gradient-to-r from-transparent to-[#C5A059]/60" />
      <svg width="26" height="14" viewBox="0 0 26 14" fill="none" className="text-[#C5A059]">
        <path
          d="M13 1C11.2 4.2 8 6.2 2 7C8 7.8 11.2 9.8 13 13C14.8 9.8 18 7.8 24 7C18 6.2 14.8 4.2 13 1Z"
          stroke="currentColor"
          strokeWidth="1.2"
          fill="#F2D7D9"
          fillOpacity="0.45"
        />
        <circle cx="13" cy="7" r="1.8" fill="currentColor" />
      </svg>
      <span className="h-px w-12 bg-gradient-to-l from-transparent to-[#C5A059]/60" />
    </div>
  );
}

export function BotanicalCorner({ className = '' }: { className?: string }) {
  return (
    <svg
      width="120"
      height="120"
      viewBox="0 0 120 120"
      fill="none"
      className={`pointer-events-none select-none opacity-35 ${className}`}
    >
      <path d="M8 110C18 64 52 28 112 10" stroke="#C5A059" strokeWidth="1" strokeDasharray="2 2" />
      <path d="M22 76C14 66 14 54 22 46C30 54 30 66 22 76Z" fill="#F2D7D9" stroke="#C5A059" strokeWidth="0.9" />
      <path d="M46 46C40 34 44 22 54 18C60 28 56 42 46 46Z" fill="#EFE9DD" stroke="#C5A059" strokeWidth="0.9" />
      <path d="M74 26C72 16 78 8 88 8C88 18 82 26 74 26Z" fill="#F2D7D9" stroke="#C5A059" strokeWidth="0.9" />
      <circle cx="34" cy="60" r="3" fill="#C5A059" fillOpacity="0.55" />
      <circle cx="62" cy="34" r="2.5" fill="#C5A059" fillOpacity="0.55" />
    </svg>
  );
}

export function LuxuryCard({
  children,
  className = '',
  hover = false,
  delay = 0,
}: {
  children: React.ReactNode;
  className?: string;
  hover?: boolean;
  delay?: number;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay, ease: [0.22, 1, 0.36, 1] }}
      className={`luxury-card ${hover ? 'luxury-card-hover' : ''} ${className}`}
    >
      {children}
    </motion.div>
  );
}

export function LuxuryModal({
  open,
  onClose,
  title,
  subtitle,
  maxWidth = 'max-w-2xl',
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  maxWidth?: string;
  children: React.ReactNode;
}) {
  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="absolute inset-0 bg-[#2E251C]/40 backdrop-blur-sm"
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.97, y: 8 }}
            transition={{ duration: 0.22, ease: 'easeOut' }}
            className={`relative z-10 w-full ${maxWidth} max-h-[90vh] overflow-y-auto rounded-3xl border border-[#C5A059]/30 bg-[#FFFDFA] p-6 shadow-2xl md:p-8`}
          >
            <div className="mb-5 flex items-start justify-between gap-4 border-b border-[#EFE9DD] pb-4">
              <div>
                <h3 className="font-display text-2xl font-semibold text-[#3A3127] md:text-3xl">
                  {title}
                </h3>
                {subtitle && <p className="mt-1 text-sm text-[#6B5D4D]">{subtitle}</p>}
              </div>
              <button
                type="button"
                onClick={onClose}
                className="rounded-full border border-[#E2D8C7] p-2 text-[#6B5D4D] transition hover:bg-[#EFE9DD] hover:text-[#3A3127]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {children}
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}

export function StatusBadge({
  label,
  tone = 'neutral',
}: {
  label: string;
  tone?: 'green' | 'gold' | 'blue' | 'red' | 'blush' | 'neutral';
}) {
  const styles: Record<string, string> = {
    green: 'bg-[#E9F4EC] text-[#356945] border-[#BBDDC4]',
    gold: 'bg-[#FBF3E0] text-[#8E6B24] border-[#E7CFA0]',
    blue: 'bg-[#EBF2F8] text-[#2F6189] border-[#BDD3E5]',
    red: 'bg-[#FCEBEB] text-[#9E3535] border-[#EBC0C0]',
    blush: 'bg-[#F9ECEE] text-[#9D5962] border-[#E9CBD0]',
    neutral: 'bg-[#F4EFE6] text-[#6B5D4D] border-[#E2D8C7]',
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide ${styles[tone]}`}
    >
      {label}
    </span>
  );
}
