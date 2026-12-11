import { ConciergeBell } from "lucide-react";

export function Brand({ iconOnly = false }: { iconOnly?: boolean }) {
  return (
    <span className="inline-flex min-w-0 items-center gap-2.5">
      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-forest text-sand">
        <ConciergeBell className="h-[18px] w-[18px]" strokeWidth={1.5} aria-hidden />
      </span>
      {!iconOnly && (
        <span className="truncate font-display text-lg font-medium tracking-[-0.01em]">
          AI Receptionist Sandbox
        </span>
      )}
    </span>
  );
}
