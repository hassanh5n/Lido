import { useCallback, useEffect, useRef, useState } from "react";
import { ExternalLink, RotateCcw } from "lucide-react";
import { ApiError, ingestUrl, sendChat } from "./api";
import { Brand } from "./components/Brand";
import { slipFromEvent } from "./components/BookingSlip";
import { MAX_TURNS } from "./config";
import { ChatPanel } from "./components/ChatPanel";
import { CtaBanner } from "./components/CtaBanner";
import { EventLog } from "./components/EventLog";
import { ProfileCard } from "./components/ProfileCard";
import { ThemeToggle } from "./components/ThemeToggle";
import { UrlEntry } from "./components/UrlEntry";
import type { ChatMessage, EventLogItem, IngestResponse } from "./types";

const RATE_LIMIT_KEY = "lido_ingest_cooldown_until";
const RATE_LIMIT_WINDOW_KEY = "lido_ingest_cooldown_window";

function readStoredCooldown(): { until: number | null; windowSec: number } {
  try {
    const rawUntil = Number(localStorage.getItem(RATE_LIMIT_KEY) || "0");
    const rawWin = Number(localStorage.getItem(RATE_LIMIT_WINDOW_KEY) || "3600");
    if (Number.isFinite(rawUntil) && rawUntil > Date.now()) {
      return {
        until: rawUntil,
        windowSec: Number.isFinite(rawWin) && rawWin > 0 ? rawWin : 3600,
      };
    }
  } catch {
    // Ignore storage access errors.
  }
  return { until: null, windowSec: 3600 };
}

function pageFromPath(): "home" | "chat" {
  return window.location.pathname.replace(/\/$/, "") === "/chat" ? "chat" : "home";
}

export default function App() {
  const initialCooldown = readStoredCooldown();
  const [page, setPage] = useState<"home" | "chat">(pageFromPath);
  const [urlInput, setUrlInput] = useState("");
  const [session, setSession] = useState<IngestResponse | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [events, setEvents] = useState<EventLogItem[]>([]);
  const [turnsRemaining, setTurnsRemaining] = useState(MAX_TURNS);
  const [isIngesting, setIsIngesting] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [ingestError, setIngestError] = useState<string | null>(null);
  const [chatError, setChatError] = useState<string | null>(null);
  const [rateLimitUntil, setRateLimitUntil] = useState<number | null>(
    initialCooldown.until,
  );
  const [rateLimitWindowSeconds, setRateLimitWindowSeconds] = useState(
    initialCooldown.windowSec,
  );

  const autoIngestedRef = useRef(false);
  const seenEventIds = useRef(new Set<string>());

  const navigate = useCallback((path: string) => {
    if (window.location.pathname !== path) window.history.pushState({}, "", path);
    setPage(pageFromPath());
    window.scrollTo(0, 0);
  }, []);

  useEffect(() => {
    const handlePopState = () => setPage(pageFromPath());
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  const clearRateLimit = useCallback(() => {
    setRateLimitUntil(null);
    setIngestError(null);
    try {
      localStorage.removeItem(RATE_LIMIT_KEY);
      localStorage.removeItem(RATE_LIMIT_WINDOW_KEY);
    } catch {
      // Ignore storage access errors.
    }
  }, []);

  const handleIngest = useCallback(async (targetUrl: string) => {
    setIngestError(null);
    setChatError(null);
    setIsIngesting(true);

    try {
      const data = await ingestUrl(targetUrl);
      clearRateLimit();
      seenEventIds.current.clear();
      setSession(data);
      setEvents([]);
      setTurnsRemaining(MAX_TURNS);
      setMessages([
        {
          id: "welcome",
          role: "assistant",
          content: `Hi! Welcome to ${data.profile.business_name}. I can answer questions about our services, pricing, and hours, or help you book an appointment. How can I help today?`,
        },
      ]);
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) {
        const waitSec = err.retryAfterSeconds ?? 3600;
        const winSec = err.windowSeconds ?? Math.max(waitSec, 3600);
        const until = Date.now() + waitSec * 1000;
        setRateLimitUntil(until);
        setRateLimitWindowSeconds(winSec);
        try {
          localStorage.setItem(RATE_LIMIT_KEY, String(until));
          localStorage.setItem(RATE_LIMIT_WINDOW_KEY, String(winSec));
        } catch {
          // Ignore storage access errors.
        }
      }
      setIngestError(
        err instanceof Error ? err.message : "Failed to ingest website.",
      );
    } finally {
      setIsIngesting(false);
    }
  }, [clearRateLimit]);

  useEffect(() => {
    if (autoIngestedRef.current) return;
    const paramUrl = new URLSearchParams(window.location.search).get("url");
    if (paramUrl && paramUrl.trim()) {
      autoIngestedRef.current = true;
      window.history.replaceState({}, "", `/chat${window.location.search}`);
      setPage("chat");
      const trimmed = paramUrl.trim();
      setUrlInput(trimmed);
      void handleIngest(trimmed);
    }
  }, [handleIngest]);

  const handleSendMessage = async (
    text: string,
    action?: Record<string, unknown>,
  ) => {
    if (!session || isSending || turnsRemaining <= 0) return;

    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      content: text,
    };

    setMessages((prev) => [...prev, userMsg]);
    setChatError(null);
    setIsSending(true);

    try {
      const data = await sendChat(session.session_id, text, action);
      setTurnsRemaining(data.turns_remaining);
      setEvents(data.events);
      const fresh = data.events.filter((e) => !seenEventIds.current.has(e.id));
      data.events.forEach((e) => seenEventIds.current.add(e.id));
      const booking = fresh.find((e) => slipFromEvent(e));
      setMessages((prev) => [
        ...prev,
        {
          id: `assistant-${Date.now()}`,
          role: "assistant",
          content: data.reply,
          bookingEventId: booking?.id,
          uiType: data.ui_type,
          uiData: data.ui_data,
        },
      ]);
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) {
        setTurnsRemaining(0);
      }
      setChatError(
        err instanceof Error ? err.message : "Failed to send message.",
      );
    } finally {
      setIsSending(false);
    }
  };

  const handleOpenBooking = (serviceNames?: string[]) => {
    const clean = (serviceNames ?? []).filter(Boolean);
    setMessages((prev) => [
      ...prev,
      {
        id: `picker-${Date.now()}`,
        role: "assistant",
        content:
          clean.length > 0
            ? `Pick a date and time for ${clean.join(" + ")}:`
            : "Choose one or more services, a date, and a time below:",
        uiType: "booking_picker",
        uiData: clean.length > 0 ? { services: clean } : {},
      },
    ]);
  };

  const handleReset = () => {
    seenEventIds.current.clear();
    setSession(null);
    setMessages([]);
    setEvents([]);
    setTurnsRemaining(MAX_TURNS);
    setChatError(null);
    setIngestError(null);
  };

  if (page === "home" || !session) {
    return (
      <UrlEntry
        url={urlInput}
        onUrlChange={setUrlInput}
        onSubmit={(target) => {
          navigate("/chat");
          void handleIngest(target);
        }}
        onNavigate={navigate}
        isLoading={isIngesting}
        error={ingestError}
        rateLimitUntil={rateLimitUntil}
        rateLimitWindowSeconds={rateLimitWindowSeconds}
        onRateLimitExpired={clearRateLimit}
      />
    );
  }

  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#chat"
        className="sr-only z-30 rounded-lg bg-ink px-3 py-2 text-sm text-paper focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to the chat
      </a>

      <header className="glass sticky top-0 z-20 border-b border-ink/10 pt-[env(safe-area-inset-top)]">
        <div className="mx-auto flex h-16 max-w-[84rem] items-center justify-between gap-4 px-5 sm:px-8">
          <div className="flex min-w-0 items-center gap-4">
            <Brand iconOnly onNavigate={navigate} />
            <div className="min-w-0">
              <h1 className="truncate font-display text-lg font-medium leading-tight tracking-[-0.01em]">
                {session.profile.business_name}
              </h1>
              <a
                href={session.url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex max-w-[16rem] items-center gap-1 font-mono text-xs text-ink3 transition-colors duration-150 hover:text-ink sm:max-w-md"
              >
                <span className="truncate">{session.url}</span>
                <ExternalLink className="h-3 w-3 shrink-0" aria-hidden />
              </a>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-3">
            <span className="hidden font-mono text-xs text-ink3 tnum md:block">
              {session.pages_scraped} page{session.pages_scraped === 1 ? "" : "s"} read in {session.scrape_ms.toLocaleString("en-GB")} ms
            </span>
            <ThemeToggle />
            <button type="button" onClick={handleReset} className="btn btn-ghost">
              <RotateCcw className="h-3.5 w-3.5" aria-hidden />
              <span className="hidden sm:inline">Try another URL</span>
              <span className="sm:hidden">New URL</span>
            </button>
          </div>
        </div>
      </header>

      <main id="chat" className="mx-auto w-full max-w-[84rem] flex-1 px-5 py-5 sm:px-8">
        <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_26rem]">
          <ChatPanel
            profile={session.profile}
            messages={messages}
            events={events}
            turnsRemaining={turnsRemaining}
            isSending={isSending}
            error={chatError}
            onSendMessage={(text, action) => void handleSendMessage(text, action)}
            onOpenBooking={handleOpenBooking}
            onReset={handleReset}
          />

          <aside className="space-y-5">
            <ProfileCard profile={session.profile} warnings={session.warnings ?? []} />
            <EventLog events={events} />
            <CtaBanner />
          </aside>
        </div>
      </main>
    </div>
  );
}
