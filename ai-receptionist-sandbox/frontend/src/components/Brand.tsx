export function Brand({ iconOnly = false }: { iconOnly?: boolean }) {
  return (
    <span className="inline-flex min-w-0 items-center gap-2.5">
      <img
        src="/lido-logo.jpg"
        alt={iconOnly ? "Lido" : ""}
        className="h-9 w-9 shrink-0 rounded-xl border border-ink/10 object-cover shadow-sm"
      />
      {!iconOnly && (
        <span className="truncate font-display text-lg font-medium tracking-[-0.01em]">
          Lido
        </span>
      )}
    </span>
  );
}
