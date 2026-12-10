import { useCallback, useEffect, useRef, useState } from "react";
import { ExternalLink, RotateCcw, Workflow } from "lucide-react";
import { ApiError, ingestUrl, sendChat } from "./api";
import { ChatPanel } from "./components/ChatPanel";
import { CtaBanner } from "./components/CtaBanner";
import { EventLog } from "./components/EventLog";
import { ProfileCard } from "./components/ProfileCard";
import { UrlEntry } from "./components/UrlEntry";
import type { ChatMessage, EventLogItem, IngestResponse } from "./types";

const MAX_TURNS = 15;

export default function App() {
  const [urlInput, setUrlInput] = useState("");
  const [session, setSession] = useState<IngestResponse | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [events, setEvents] = useState<EventLogItem[]>([]);
  const [turnsRemaining, setTurnsRemaining] = useState(MAX_TURNS);
  const [isIngesting, setIsIngesting] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [ingestError, setIngestError] = useState<string | null>(null);
  const [chatError, setChatError] = useState<string | null>(null);

  const autoIngestedRef = useRef(false);

  const handleIngest = useCallback(async (targetUrl: string) => {
    setIngestError(null);
    setChatError(null);
    setIsIngesting(true);

    try {
      const data = await ingestUrl(targetUrl);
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
      setIngestError(
        err instanceof Error ? err.message : "Failed to ingest website.",
      );
    } finally {
      setIsIngesting(false);
    }
  }, []);

  useEffect(() => {
    if (autoIngestedRef.current) return;
    const paramUrl = new URLSearchParams(window.location.search).get("url");
    if (paramUrl && paramUrl.trim()) {
      autoIngestedRef.current = true;
      const trimmed = paramUrl.trim();
      setUrlInput(trimmed);
      void handleIngest(trimmed);
    }
  }, [handleIngest]);

  const handleSendMessage = async (text: string) => {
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
      const data = await sendChat(session.session_id, text);
      setTurnsRemaining(data.turns_remaining);
      setEvents(data.events);
      setMessages((prev) => [
        ...prev,
        {
          id: `assistant-${Date.now()}`,
          role: "assistant",
          content: data.reply,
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

  const handleReset = () => {
    setSession(null);
    setMessages([]);
    setEvents([]);
    setTurnsRemaining(MAX_TURNS);
    setChatError(null);
    setIngestError(null);
  };

  if (!session) {
    return (
      <UrlEntry
        url={urlInput}
        onUrlChange={setUrlInput}
        onSubmit={(target) => void handleIngest(target)}
        isLoading={isIngesting}
        error={ingestError}
      />
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <header className="bg-slate-900 text-white border-b border-slate-800 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="h-8 w-8 rounded-lg bg-emerald-500/15 border border-emerald-400/30 flex items-center justify-center shrink-0">
              <Workflow className="h-4 w-4 text-emerald-400" />
            </div>
            <div className="min-w-0">
              <h1 className="font-semibold text-sm sm:text-base truncate">
                {session.profile.business_name}
              </h1>
              <a
                href={session.url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-slate-200 truncate max-w-xs sm:max-w-md"
              >
                <span className="truncate">{session.url}</span>
                <ExternalLink className="h-3 w-3 shrink-0" />
              </a>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="hidden sm:inline-flex px-2.5 py-1 rounded-full bg-slate-800 border border-slate-700 text-slate-300 font-mono text-xs">
              {session.pages_scraped} page{session.pages_scraped === 1 ? "" : "s"} &bull; {session.scrape_ms}ms
            </span>
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-white text-xs font-medium transition-colors"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Try Another URL
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-5 space-y-5">
            <ProfileCard profile={session.profile} />
            <EventLog events={events} />
            <CtaBanner />
          </div>

          <div className="lg:col-span-7">
            <ChatPanel
              businessName={session.profile.business_name}
              messages={messages}
              turnsRemaining={turnsRemaining}
              isSending={isSending}
              error={chatError}
              onSendMessage={(text) => void handleSendMessage(text)}
              onReset={handleReset}
            />
          </div>
        </div>
      </main>
    </div>
  );
}
