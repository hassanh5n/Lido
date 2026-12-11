import { useState, type FormEvent } from "react";
import { Calendar, Check, Clock, MapPin, Phone, Sparkles } from "lucide-react";
import type { ServiceItem } from "../types";

const DEFAULT_SLOTS = ["10:00", "11:30", "14:00", "16:15"];

function isoOffsetDate(daysAhead: number): string {
  const d = new Date();
  d.setDate(d.getDate() + daysAhead);
  return d.toISOString().slice(0, 10);
}

function nextFridayIso(): string {
  const d = new Date();
  const delta = (5 - d.getDay() + 7) % 7 || 7;
  d.setDate(d.getDate() + delta);
  return d.toISOString().slice(0, 10);
}

export function ServicePickerCard({
  services,
  onSelectService,
}: {
  services: ServiceItem[];
  onSelectService: (serviceName: string) => void;
}) {
  const [expanded, setExpanded] = useState(false);

  if (services.length === 0) {
    return (
      <div className="max-w-[26rem] rounded-2xl border border-ink/15 bg-paper p-3.5 text-sm">
        <p className="text-ink2">No structured service menu was listed on the site.</p>
        <button
          type="button"
          onClick={() => onSelectService("Appointment")}
          className="btn btn-ink mt-2.5 min-h-9 px-3.5 text-xs"
        >
          Book an appointment
        </button>
      </div>
    );
  }

  const visible = expanded ? services : services.slice(0, 5);

  return (
    <div className="max-w-[28rem] rounded-2xl border border-ink/15 bg-paper p-3 shadow-sm">
      <div className="space-y-1.5">
        {visible.map((s, idx) => (
          <div
            key={`${s.name}-${idx}`}
            className="flex items-center justify-between gap-2 rounded-xl border border-ink/10 bg-surface px-3 py-2"
          >
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-ink">{s.name}</p>
              <p className="text-xs text-ink3 tnum">
                {[s.duration !== "Not listed" ? s.duration : "", s.price]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            </div>
            <button
              type="button"
              onClick={() => onSelectService(s.name)}
              className="btn btn-ink min-h-8 shrink-0 rounded-lg px-3 text-xs"
            >
              Book
            </button>
          </div>
        ))}
      </div>

      {services.length > 5 && (
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="mt-2 text-xs font-medium text-ink2 underline-offset-2 hover:text-ink hover:underline"
        >
          {expanded ? "Show fewer" : `Show all ${services.length} services`}
        </button>
      )}
    </div>
  );
}

export function HoursLocationCard({
  openingHours,
  location,
  contactInfo,
  onBookVisit,
}: {
  openingHours: string;
  location: string;
  contactInfo: string;
  onBookVisit: () => void;
}) {
  return (
    <div className="max-w-[26rem] rounded-2xl border border-ink/15 bg-paper p-4 shadow-sm">
      <dl className="space-y-2.5 text-sm">
        <div className="flex items-start gap-2.5">
          <Clock className="mt-0.5 h-4 w-4 shrink-0 text-ink3" aria-hidden />
          <div>
            <dt className="text-xs text-ink3">Opening hours</dt>
            <dd className="text-ink">{openingHours}</dd>
          </div>
        </div>
        <div className="flex items-start gap-2.5">
          <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-ink3" aria-hidden />
          <div>
            <dt className="text-xs text-ink3">Location</dt>
            <dd className="text-ink">{location}</dd>
          </div>
        </div>
        <div className="flex items-start gap-2.5">
          <Phone className="mt-0.5 h-4 w-4 shrink-0 text-ink3" aria-hidden />
          <div>
            <dt className="text-xs text-ink3">Contact</dt>
            <dd className="text-ink">{contactInfo}</dd>
          </div>
        </div>
      </dl>

      <button
        type="button"
        onClick={onBookVisit}
        className="btn btn-ink mt-3.5 min-h-9 w-full text-xs"
      >
        Book a visit
      </button>
    </div>
  );
}

function normalizeDate(raw?: string): string {
  if (!raw) return isoOffsetDate(1);
  if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) return raw;
  if (raw.toLowerCase().includes("today")) return isoOffsetDate(0);
  if (raw.toLowerCase().includes("fri")) return nextFridayIso();
  return isoOffsetDate(1);
}

export function BookingFlowCard({
  services,
  initialService,
  initialDate,
  slots,
  disabled,
  onConfirm,
}: {
  services: ServiceItem[];
  initialService?: string;
  initialDate?: string;
  slots?: string[];
  disabled?: boolean;
  onConfirm: (payload: {
    service_name: string;
    date: string;
    time: string;
    customer_name: string;
    customer_email: string;
  }) => void;
}) {
  const serviceOptions = services.map((s) => s.name);
  const [serviceName, setServiceName] = useState(
    initialService || serviceOptions[0] || "Appointment",
  );
  const [date, setDate] = useState(normalizeDate(initialDate));
  const [time, setTime] = useState((slots && slots[0]) || DEFAULT_SLOTS[0]);
  const [customerName, setCustomerName] = useState("");
  const [customerEmail, setCustomerEmail] = useState("");
  const [submitted, setSubmitted] = useState(false);

  const timeOptions = slots && slots.length > 0 ? slots : DEFAULT_SLOTS;
  const dateChips = [
    { label: "Today", value: isoOffsetDate(0) },
    { label: "Tomorrow", value: isoOffsetDate(1) },
    { label: "Friday", value: nextFridayIso() },
  ];

  const isLocked = Boolean(disabled || submitted);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (isLocked || !customerName.trim() || !date || !time) return;
    setSubmitted(true);
    onConfirm({
      service_name: serviceName.trim() || "Appointment",
      date,
      time,
      customer_name: customerName.trim(),
      customer_email: customerEmail.trim(),
    });
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="max-w-[28rem] space-y-3 rounded-2xl border border-ink/15 bg-paper p-4 shadow-sm"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-medium text-ink2">
          <Sparkles className="h-3.5 w-3.5 text-ok" aria-hidden />
          Quick booking
        </span>
        {submitted && (
          <span className="inline-flex items-center gap-1 text-xs font-medium text-ok">
            <Check className="h-3.5 w-3.5" aria-hidden />
            Sent
          </span>
        )}
      </div>

      {serviceOptions.length > 0 ? (
        <div>
          <label className="mb-1.5 block text-xs text-ink3">Service</label>
          <div className="flex flex-wrap gap-1.5">
            {serviceOptions.slice(0, 6).map((name) => {
              const active = serviceName === name;
              return (
                <button
                  key={name}
                  type="button"
                  disabled={isLocked}
                  onClick={() => setServiceName(name)}
                  className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                    active
                      ? "border-ink bg-ink text-paper"
                      : "border-ink/15 bg-surface text-ink hover:bg-ink/5"
                  }`}
                >
                  {name}
                </button>
              );
            })}
          </div>
        </div>
      ) : (
        <div>
          <label className="mb-1 block text-xs text-ink3">Service</label>
          <input
            type="text"
            value={serviceName}
            disabled={isLocked}
            onChange={(e) => setServiceName(e.target.value)}
            className="field min-h-9 px-3 py-1.5 text-sm"
            placeholder="e.g. Consultation"
          />
        </div>
      )}

      <div>
        <label className="mb-1.5 block text-xs text-ink3">Date</label>
        <div className="flex flex-wrap items-center gap-1.5">
          {dateChips.map((chip) => {
            const active = date === chip.value;
            return (
              <button
                key={chip.label}
                type="button"
                disabled={isLocked}
                onClick={() => setDate(chip.value)}
                className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                  active
                    ? "border-ink bg-ink text-paper"
                    : "border-ink/15 bg-surface text-ink hover:bg-ink/5"
                }`}
              >
                {chip.label}
              </button>
            );
          })}
          <label className="inline-flex items-center gap-1 rounded-lg border border-ink/15 bg-surface px-2 py-1 text-xs text-ink">
            <Calendar className="h-3 w-3 text-ink3" aria-hidden />
            <input
              type="date"
              value={date}
              disabled={isLocked}
              onChange={(e) => setDate(e.target.value)}
              className="bg-transparent text-xs outline-none tnum"
            />
          </label>
        </div>
      </div>

      <div>
        <label className="mb-1.5 block text-xs text-ink3">Available times</label>
        <div className="flex flex-wrap gap-1.5">
          {timeOptions.map((slot) => {
            const active = time === slot;
            return (
              <button
                key={slot}
                type="button"
                disabled={isLocked}
                onClick={() => setTime(slot)}
                className={`rounded-lg border px-3 py-1.5 font-mono text-xs transition-colors tnum ${
                  active
                    ? "border-ink bg-ink text-paper"
                    : "border-ink/15 bg-surface text-ink hover:bg-ink/5"
                }`}
              >
                {slot}
              </button>
            );
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        <input
          type="text"
          value={customerName}
          disabled={isLocked}
          required
          onChange={(e) => setCustomerName(e.target.value)}
          placeholder="Your name *"
          className="field min-h-9 px-3 py-1.5 text-sm"
        />
        <input
          type="email"
          value={customerEmail}
          disabled={isLocked}
          onChange={(e) => setCustomerEmail(e.target.value)}
          placeholder="Email (optional)"
          className="field min-h-9 px-3 py-1.5 text-sm"
        />
      </div>

      <button
        type="submit"
        disabled={isLocked || !customerName.trim()}
        className="btn btn-ink min-h-9 w-full text-xs"
      >
        Confirm {time} on {date}
      </button>
    </form>
  );
}
