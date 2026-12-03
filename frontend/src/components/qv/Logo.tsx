export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <svg viewBox="0 0 32 32" className="h-7 w-7 shrink-0" aria-hidden>
        <circle cx="16" cy="16" r="13" fill="none" stroke="var(--cyan)" strokeWidth="1.2" />
        <circle cx="16" cy="16" r="7.5" fill="none" stroke="var(--lime)" strokeWidth="2" />
        <circle cx="16" cy="16" r="2.2" fill="var(--lime)" />
        <path d="M3 16h5M24 16h5M16 3v5M16 24v5" stroke="var(--cyan)" strokeWidth="1.2" />
      </svg>
      {!compact && (
        <span className="font-display text-[1.05rem] font-semibold tracking-tight">
          Quality<span className="text-primary">Vision</span>
        </span>
      )}
    </div>
  );
}
