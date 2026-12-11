import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { AlertCircle, ArrowUp, RotateCcw } from "lucide-react";
import { MAX_TURNS } from "../config";
import type { BusinessProfile, ChatMessage, EventLogItem, ServiceItem } from "../types";
import { BookingSlip, slipFromEvent } from "./BookingSlip";
import {
  BookingFlowCard,
  HoursLocationCard,
  ServicePickerCard,
} from "./InteractiveCards";

const STARTER_CHIPS = [
  "What services and prices do you offer?",
  "What are your opening hours?",
  "I'd like to book an appointment",
];

export function Bubble({ role, children }: { role: "user" | "assistant"; children: ReactNode }) {
  return (
    <div
      className={`max-w-[85%] whitespace-pre-wrap break-words rounded-2xl px-4 py-2.5 text-[15px] leading-relaxed ${
        role === "user"
          ? "ml-auto rounded-br-md bg-ink text-paper"
          : "mr-auto rounded-bl-md bg-sunk text-ink"
      }`}
    >
      {children}
    </div>
  );
}

interface ChatPanelProps {
  profile: BusinessProfile;
  messages: ChatMessage[];
  events: EventLogItem[];
  turnsRemaining: number;
  isSending: boolean;
  error: string | null;
  onSendMessage: (text: string, action?: Record<string, unknown>) => void;
  onOpenBooking: (serviceNames?: string[]) => void;
  onReset: () => void;
}

export function ChatPanel({
  profile,
  messages,
  events,
  turnsRemaining,
  isSending,
  error,
  onSendMessage,
  onOpenBooking,
  onReset,
}: ChatPanelProps) {
  const [input, setInput] = useState("");
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  // Scroll the conversation itself, never the page.
  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollTo({ top: el.scrollHeight, behavior: calm ? "auto" : "smooth" });
  }, [messages, isSending]);

  // Pointer devices start ready to type; touch devices don't get a surprise keyboard.
  useEffect(() => {
    if (window.matchMedia("(pointer: fine)").matches) inputRef.current?.focus();
  }, []);

  const limitReached = turnsRemaining <= 0;
  const showStarters = !limitReached;
  const low = turnsRemaining <= 3;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const text = input.trim();
    if (!text || isSending || limitReached) return;
    setInput("");
    onSendMessage(text);
  };

  return (
    <section
      aria-label="Chat with the receptionist"
      className="panel flex h-[min(40rem,calc(100dvh-7.5rem))] min-h-[28rem] flex-col overflow-hidden shadow-[0_24px_48px_-32px_rgb(var(--ink)/0.4)] lg:sticky lg:top-[5.25rem] lg:h-[calc(100dvh-6.5rem)]"
    >
      <div className="flex items-center justify-between gap-4 border-b border-ink/10 px-5 py-3.5">
        <div className="flex min-w-0 items-center gap-2.5">
          <span className="h-2.5 w-2.5 shrink-0 rounded-full bg-sage ring-4 ring-sage/25" aria-hidden />
          <div className="min-w-0">
            <h2 className="truncate font-display text-lg font-medium leading-tight tracking-[-0.01em]">
              {profile.business_name} · 24/7 Booking Desk
            </h2>
            <p className="truncate text-xs text-ink3">Lido</p>
          </div>
        </div>

        <div className="shrink-0 text-right" role="status">
          <p className={`text-xs tnum ${low ? "font-medium text-warn" : "text-ink3"}`}>
            {turnsRemaining} of {MAX_TURNS} turns left
          </p>
          <div className="mt-1.5 h-1 w-24 overflow-hidden rounded-full bg-ink/10">
            <div
              className={`h-full rounded-full transition-[width] duration-500 ease-out ${
                low ? "bg-warn" : "bg-ink"
              }`}
              style={{ width: `${Math.max(0, (turnsRemaining / MAX_TURNS) * 100)}%` }}
            />
          </div>
        </div>
      </div>

      <div
        ref={scrollRef}
        role="log"
        aria-live="polite"
        aria-label="Conversation"
        className="flex-1 space-y-3 overflow-y-auto overscroll-contain px-5 py-5"
      >
        {messages.map((msg) => {
          const slip = msg.bookingEventId
            ? slipFromEvent(events.find((e) => e.id === msg.bookingEventId) ?? ({} as EventLogItem))
            : null;
          const uiData = msg.uiData ?? {};
          const uiServices = Array.isArray(uiData.services)
            ? (uiData.services as ServiceItem[])
            : profile.services;
          const uiSlots = Array.isArray(uiData.slots)
            ? (uiData.slots as string[])
            : undefined;
          const serviceNames = Array.isArray(uiData.services)
            ? uiData.services.filter((service): service is string => typeof service === "string")
            : [];
          const initialServices = serviceNames.length > 0
            ? serviceNames
            : typeof uiData.service_name === "string"
              ? [uiData.service_name]
              : undefined;

          return (
            <div key={msg.id} className="animate-rise space-y-3">
              <Bubble role={msg.role}>{msg.content}</Bubble>

              {msg.uiType === "services" && (
                <ServicePickerCard
                  services={uiServices}
                  onSelectServices={(serviceNames) => onOpenBooking(serviceNames)}
                />
              )}

              {msg.uiType === "hours" && (
                <HoursLocationCard
                  openingHours={String(uiData.opening_hours ?? profile.opening_hours)}
                  location={String(uiData.location ?? profile.location)}
                  contactInfo={String(uiData.contact_info ?? profile.contact_info)}
                  onBookVisit={() => onOpenBooking()}
                />
              )}

              {(msg.uiType === "booking_picker" || msg.uiType === "slots") && (
                <BookingFlowCard
                  services={profile.services}
                  initialServices={initialServices}
                  initialDate={
                    typeof uiData.date === "string" ? uiData.date : undefined
                  }
                  slots={uiSlots}
                  disabled={isSending || limitReached}
                  onConfirm={(booking) => {
                    onSendMessage(
                      `Book ${booking.service_name} on ${booking.date} at ${booking.time} for ${booking.customer_name}`,
                      { type: "book", ...booking },
                    );
                  }}
                />
              )}

              {slip && <BookingSlip slip={slip} />}
            </div>
          );
        })}

        {isSending && (
          <div
            className="mr-auto flex w-fit animate-rise items-center gap-1.5 rounded-2xl rounded-bl-md bg-sunk px-4 py-3.5"
            role="status"
            aria-label="Receptionist is typing"
          >
            {[0, 1, 2].map((i) => (
              <span
                key={i}
                className="h-1.5 w-1.5 animate-dot rounded-full bg-ink2"
                style={{ animationDelay: `${i * 160}ms` }}
              />
            ))}
          </div>
        )}
      </div>

      {error && (
        <div
          role="alert"
          className="mx-4 mb-3 flex items-start justify-between gap-3 rounded-2xl border border-err/25 bg-paper px-4 py-3 shadow-sm"
        >
          <div className="flex items-start gap-2.5">
            <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-err/10 text-err">
              <AlertCircle className="h-4 w-4" aria-hidden />
            </span>
            <div>
              <p className="text-xs font-medium text-ink">
                {limitReached ? "Session turn limit reached" : "Message couldn't be delivered"}
              </p>
              <p className="mt-0.5 text-xs leading-relaxed text-ink2">{error}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onReset}
            className="btn btn-ghost min-h-9 shrink-0 px-3 text-xs"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden />
            Try another URL
          </button>
        </div>
      )}

      <div className="space-y-3 border-t border-ink/10 p-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
        {showStarters && (
          <div className="flex flex-wrap gap-2">
            {STARTER_CHIPS.map((chip) => (
              <button
                key={chip}
                type="button"
                disabled={isSending}
                onClick={() => onSendMessage(chip)}
                className="btn btn-ghost min-h-10 whitespace-normal py-1.5 text-left"
              >
                {chip}
              </button>
            ))}
          </div>
        )}

        <form onSubmit={handleSubmit} className="flex items-center gap-2">
          <label htmlFor="chat-message" className="sr-only">
            Message
          </label>
          <input
            id="chat-message"
            ref={inputRef}
            name="message"
            type="text"
            autoComplete="off"
            enterKeyHint="send"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={limitReached}
            placeholder={
              limitReached
                ? "Turn limit reached. Start a new demo to continue"
                : "Ask a question or book a visit…"
            }
            className="field min-h-11 px-4 py-2.5"
          />
          <button
            type="submit"
            disabled={isSending || limitReached || !input.trim()}
            aria-label="Send message"
            className="btn btn-ink h-11 w-11 shrink-0 rounded-xl p-0"
          >
            <ArrowUp className="h-[18px] w-[18px]" strokeWidth={2} aria-hidden />
          </button>
        </form>
      </div>
    </section>
  );
}
