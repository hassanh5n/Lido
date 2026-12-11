import { useState, type FormEvent } from "react";
import { Calendar, Check, Clock, MapPin, Phone, Search, Sparkles } from "lucide-react";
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

function normalizeDate(raw?: string): string {
  if (!raw) return isoOffsetDate(1);
  if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) return raw;
  if (raw.toLowerCase().includes("today")) return isoOffsetDate(0);
  if (raw.toLowerCase().includes("fri")) return nextFridayIso();
  return isoOffsetDate(1);
}

export function ServicePickerCard({
  services,
  onSelectServices,
}: {
  services: ServiceItem[];
  onSelectServices: (serviceNames: string[]) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string[]>([]);

  if (services.length === 0) {
    return (
      <div className="max-w-[26rem] rounded-2xl border border-ink/15 bg-paper p-3.5 text-sm">
        <p className="text-ink2">No structured service menu was listed on the site.</p>
        <button
          type="button"
          onClick={() => onSelectServices(["Appointment"])}
          className="btn btn-ink mt-2.5 min-h-9 px-3.5 text-xs"
        >
          Book an appointment
        </button>
      </div>
    );
  }

  const trimmedQuery = query.trim().toLowerCase();
  const filtered = trimmedQuery
    ? services.filter((s) => s.name.toLowerCase().includes(trimmedQuery))
    : services;
  const visible = expanded || trimmedQuery ? filtered : filtered.slice(0, 6);

  const toggleService = (name: string) => {
    setSelected((prev) =>
      prev.includes(name) ? prev.filter((item) => item !== name) : [...prev, name],
    );
  };

  return (
    <div className="max-w-[29rem] rounded-2xl border border-ink/15 bg-paper p-3 shadow-sm">
      {services.length > 6 && (
        <div className="relative mb-2.5">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink3"
            aria-hidden
          />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={`Search ${services.length} services...`}
            aria-label="Filter services"
            className="field min-h-9 py-1.5 pl-8 pr-3 text-xs"
          />
        </div>
      )}

      <div className="max-h-72 space-y-1.5 overflow-y-auto pr-0.5">
        {visible.length === 0 ? (
          <p className="py-3 text-center text-xs text-ink3">No matching services.</p>
        ) : (
          visible.map((s, idx) => {
            const isChecked = selected.includes(s.name);
            return (
              <div
                key={`${s.name}-${idx}`}
                className={`flex items-center justify-between gap-2 rounded-xl border px-3 py-2 transition-colors ${
                  isChecked
                    ? "border-ink bg-ink/5"
                    : "border-ink/10 bg-surface"
                }`}
              >
                <button
                  type="button"
                  onClick={() => toggleService(s.name)}
                  className="flex min-w-0 flex-1 items-center gap-2.5 text-left"
                >
                  <span
                    className={`grid h-4 w-4 shrink-0 place-items-center rounded border transition-colors ${
                      isChecked
                        ? "border-ink bg-ink text-paper"
                        : "border-ink/25 bg-paper"
                    }`}
                    aria-hidden
                  >
                    {isChecked && <Check className="h-3 w-3" strokeWidth={3} />}
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium text-ink">
                      {s.name}
                    </span>
                    <span className="block text-xs text-ink3 tnum">
                      {[s.duration !== "Not listed" ? s.duration : "", s.price]
                        .filter(Boolean)
                        .join(" · ")}
                    </span>
                  </span>
                </button>
                <button
                  type="button"
                  onClick={() => onSelectServices([s.name])}
                  className="btn btn-ghost min-h-8 shrink-0 rounded-lg px-2.5 text-xs"
                >
                  Book
                </button>
              </div>
            );
          })
        )}
      </div>

      <div className="mt-2.5 flex items-center justify-between gap-2">
        {services.length > 6 && !trimmedQuery ? (
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="text-xs font-medium text-ink2 underline-offset-2 hover:text-ink hover:underline"
          >
            {expanded ? "Show fewer" : `Show all ${services.length} services`}
          </button>
        ) : (
          <span className="text-[11px] text-ink3">
            Tap rows to select multiple services
          </span>
        )}

        {selected.length > 0 && (
          <button
            type="button"
            onClick={() => onSelectServices(selected)}
            className="btn btn-ink min-h-8 rounded-lg px-3 text-xs"
          >
            Book {selected.length} selected
          </button>
        )}
      </div>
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

export function BookingFlowCard({
  services,
  initialServices,
  initialDate,
  slots,
  disabled,
  onConfirm,
}: {
  services: ServiceItem[];
  initialServices?: string[];
  initialDate?: string;
  slots?: string[];
  disabled?: boolean;
  onConfirm: (payload: {
    service_name: string;
    services: string[];
    date: string;
    time: string;
    customer_name: string;
    customer_email: string;
  }) => void;
}) {
  const serviceOptions = services.map((s) => s.name);
  const [selectedServices, setSelectedServices] = useState<string[]>(() => {
    if (initialServices && initialServices.length > 0) return initialServices;
    return serviceOptions[0] ? [serviceOptions[0]] : ["Appointment"];
  });
  const [customService, setCustomService] = useState("");
  const [serviceFilter, setServiceFilter] = useState("");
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
  const filteredServices = serviceFilter.trim()
    ? serviceOptions.filter((name) =>
        name.toLowerCase().includes(serviceFilter.trim().toLowerCase()),
      )
    : serviceOptions;

  const toggleService = (name: string) => {
    setSelectedServices((prev) =>
      prev.includes(name) ? prev.filter((item) => item !== name) : [...prev, name],
    );
  };

  const finalServices =
    serviceOptions.length > 0
      ? selectedServices
      : [customService.trim() || selectedServices[0] || "Appointment"];

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (isLocked || !customerName.trim() || finalServices.length === 0 || !date || !time) {
      return;
    }
    setSubmitted(true);
    onConfirm({
      service_name: finalServices.join(" + "),
      services: finalServices,
      date,
      time,
      customer_name: customerName.trim(),
      customer_email: customerEmail.trim(),
    });
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="max-w-[29rem] space-y-3 rounded-2xl border border-ink/15 bg-paper p-4 shadow-sm"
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
          <div className="mb-1.5 flex items-baseline justify-between gap-2">
            <label className="text-xs text-ink3">
              Services (tap to choose one or more)
            </label>
            <span className="font-mono text-[11px] text-ink2 tnum">
              {selectedServices.length} selected
            </span>
          </div>
          {serviceOptions.length > 8 && (
            <div className="relative mb-2">
              <Search
                className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink3"
                aria-hidden
              />
              <input
                type="text"
                value={serviceFilter}
                disabled={isLocked}
                onChange={(e) => setServiceFilter(e.target.value)}
                placeholder="Filter services..."
                className="field min-h-8 py-1 pl-8 pr-3 text-xs"
              />
            </div>
          )}
          <div className="flex max-h-36 flex-wrap gap-1.5 overflow-y-auto pr-0.5">
            {filteredServices.map((name) => {
              const active = selectedServices.includes(name);
              return (
                <button
                  key={name}
                  type="button"
                  disabled={isLocked}
                  onClick={() => toggleService(name)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                    active
                      ? "border-ink bg-ink text-paper"
                      : "border-ink/15 bg-surface text-ink hover:bg-ink/5"
                  }`}
                >
                  {active && <Check className="h-3 w-3 shrink-0" strokeWidth={2.5} aria-hidden />}
                  <span>{name}</span>
                </button>
              );
            })}
          </div>
        </div>
      ) : (
        <div>
          <label className="mb-1 block text-xs text-ink3">Service(s)</label>
          <input
            type="text"
            value={customService}
            disabled={isLocked}
            onChange={(e) => setCustomService(e.target.value)}
            className="field min-h-9 px-3 py-1.5 text-sm"
            placeholder="e.g. Haircut + Basic Facial"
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
        disabled={isLocked || !customerName.trim() || finalServices.length === 0}
        className="btn btn-ink min-h-9 w-full text-xs"
      >
        Confirm {finalServices.length > 1 ? `${finalServices.length} services` : finalServices[0]} at {time}
      </button>
    </form>
  );
}
