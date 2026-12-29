import React from 'react';
import { Sparkles } from 'lucide-react';

interface TypingIndicatorProps {
  label?: string;
}

export const TypingIndicator: React.FC<TypingIndicatorProps> = ({
  label = 'Searching The Digital Deadlock…',
}) => {
  return (
    <div
      className="inline-flex items-center gap-2.5 rounded-full border border-white/[0.08] bg-white/[0.03] px-3.5 py-1.5 text-xs text-slate-300"
      role="status"
      aria-live="polite"
    >
      <Sparkles className="w-3.5 h-3.5 text-sky-400 animate-pulse" />
      <span>{label}</span>
      <span className="inline-flex items-center gap-1 ml-0.5" aria-hidden="true">
        <span className="typing-dot w-1.5 h-1.5 rounded-full bg-sky-400" />
        <span className="typing-dot w-1.5 h-1.5 rounded-full bg-sky-400" />
        <span className="typing-dot w-1.5 h-1.5 rounded-full bg-indigo-400" />
      </span>
    </div>
  );
};
