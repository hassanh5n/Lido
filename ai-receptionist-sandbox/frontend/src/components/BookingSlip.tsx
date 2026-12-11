import { Check } from "lucide-react";
import type { EventLogItem } from "../types";

export interface SlipData {
  service: string;
  when: string;
  customer: string;
  id: string;
  synced: boolean;
  fallback?: boolean;
}

type Bag = Record<string, unknown> | undefined;

function readable(value: unknown): string {
  if (typeof value === "string") return value.trim();
  if (Array.isArray(value)) return value.map(readable).filter(Boolean).join(" + ");
  if (value && typeof value === "object") {
    const item = value as Record<string, unknown>;
    return readable(item.name ?? item.service_name ?? item.service);
  }
  return "";
}

const pick = (bag: Bag, ...keys: string[]) => {
  for (const k of keys) {
    const value = readable(bag?.[k]);
    if (value) return value;
  }
  return "";
};

function prettyDate(date: string) {
  const d = new Date(`${date}T00:00`);
  return Number.isNaN(d.getTime())
    ? date
    : d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
}

/** Turns a booking tool call into slip data; null for non-booking events. */
export function slipFromEvent(evt: EventLogItem): SlipData | null {
  if (evt.tool !== "create_booking") return null;
  if (evt.status !== "success" && evt.status !== "fallback") return null;
  const service = pick(evt.request, "service_name", "service");
  const date = pick(evt.request, "date");
  if (!service && !date) return null;
  const time = pick(evt.request, "time");
  return {
    service: service || "Appointment",
    when: [date && prettyDate(date), time].filter(Boolean).join(" · "),
    customer: pick(evt.request, "customer_name", "name") || "Guest",
    id: pick(evt.response, "booking_id") || evt.id,
    synced: evt.response?.calendar_synced === true,
    fallback: evt.status === "fallback",
  };
}

export function BookingSlip({ slip }: { slip: SlipData }) {
  return (
    <article
      aria-label="Booking confirmation"
      className="w-full max-w-[19rem] overflow-hidden rounded-2xl border border-ink/15 bg-surface shadow-[0_1px_0_rgb(var(--ink)/0.05),0_14px_28px_-16px_rgb(var(--ink)/0.35)]"
    >
      <div className="flex items-center gap-2 px-4 pt-3.5 text-sm font-medium text-ok">
        <span className="grid h-5 w-5 place-items-center rounded-full bg-ok text-surface">
          <Check className="h-3 w-3" strokeWidth={3} aria-hidden />
        </span>
        Booking confirmed
      </div>

      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 px-4 pb-4 pt-3">
        <div className="col-span-2">
          <dt className="sr-only">Service</dt>
          <dd className="font-display text-xl font-medium leading-tight tracking-[-0.01em] text-ink">
            {slip.service}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-ink3">When</dt>
          <dd className="mt-0.5 text-sm text-ink tnum">{slip.when || "To be confirmed"}</dd>
        </div>
        <div className="min-w-0">
          <dt className="text-xs text-ink3">Name</dt>
          <dd className="mt-0.5 truncate text-sm text-ink">{slip.customer}</dd>
        </div>
      </dl>

      {/* The tear line is the product's one signature detail. */}
      <div className="flex items-center justify-between gap-3 border-t border-dashed border-forest/40 bg-sand px-4 py-2.5 font-mono text-xs text-forest">
        <span className="tnum">{slip.id}</span>
        <span>
          {slip.synced
            ? "Added to calendar"
            : slip.fallback
              ? "Demo confirmed"
              : "Sent to n8n"}
        </span>
      </div>
    </article>
  );
}
