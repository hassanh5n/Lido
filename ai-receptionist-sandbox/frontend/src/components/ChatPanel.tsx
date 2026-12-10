import { useEffect, useRef, useState, type FormEvent } from "react";
import { AlertCircle, Bot, RotateCcw, Send, User } from "lucide-react";
import type { ChatMessage } from "../types";

const STARTER_CHIPS = [
  "What services and prices do you offer?",
  "What are your opening hours?",
  "I'd like to book an appointment",
];

interface ChatPanelProps {
  businessName: string;
  messages: ChatMessage[];
  turnsRemaining: number;
  isSending: boolean;
  error: string | null;
  onSendMessage: (text: string) => void;
  onReset: () => void;
}

export function ChatPanel({
  businessName,
  messages,
  turnsRemaining,
  isSending,
  error,
  onSendMessage,
  onReset,
}: ChatPanelProps) {
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending]);

  const isDisabled = isSending || turnsRemaining <= 0;
  const showStarterChips = messages.length <= 1 && turnsRemaining > 0;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isDisabled) return;
    setInput("");
    onSendMessage(trimmed);
  };

  return (
    <section className="bg-white rounded-2xl border border-slate-200 shadow-sm flex flex-col h-[640px] lg:h-[calc(100vh-8.5rem)] min-h-[520px] overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between gap-3 bg-slate-50/70">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="h-8 w-8 rounded-full bg-slate-900 text-white flex items-center justify-center shrink-0">
            <Bot className="h-4 w-4" />
          </div>
          <h2 className="text-sm sm:text-base font-semibold text-slate-900 truncate">
            {businessName} — AI Receptionist
          </h2>
        </div>

        <span
          className={`shrink-0 px-2.5 py-1 rounded-full text-xs font-medium border ${
            turnsRemaining <= 3
              ? "bg-amber-50 text-amber-800 border-amber-200"
              : "bg-slate-100 text-slate-700 border-slate-200"
          }`}
        >
          {turnsRemaining}/15 turns left
        </span>
      </div>

      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {messages.map((msg) => {
          const isUser = msg.role === "user";
          return (
            <div
              key={msg.id}
              className={`flex items-start gap-2.5 ${
                isUser ? "justify-end" : "justify-start"
              }`}
            >
              {!isUser && (
                <div className="h-7 w-7 rounded-full bg-slate-900 text-white flex items-center justify-center shrink-0 mt-0.5">
                  <Bot className="h-3.5 w-3.5" />
                </div>
              )}

              <div
                className={`max-w-[82%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap ${
                  isUser
                    ? "bg-slate-900 text-white rounded-br-md"
                    : "bg-slate-100 text-slate-800 rounded-bl-md border border-slate-200/70"
                }`}
              >
                {msg.content}
              </div>

              {isUser && (
                <div className="h-7 w-7 rounded-full bg-slate-200 text-slate-700 flex items-center justify-center shrink-0 mt-0.5">
                  <User className="h-3.5 w-3.5" />
                </div>
              )}
            </div>
          );
        })}

        {isSending && (
          <div className="flex items-start gap-2.5">
            <div className="h-7 w-7 rounded-full bg-slate-900 text-white flex items-center justify-center shrink-0 mt-0.5">
              <Bot className="h-3.5 w-3.5" />
            </div>
            <div className="px-4 py-3 rounded-2xl rounded-bl-md bg-slate-100 border border-slate-200/70 flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-slate-400 animate-bounce [animation-delay:-0.3s]" />
              <span className="h-2 w-2 rounded-full bg-slate-400 animate-bounce [animation-delay:-0.15s]" />
              <span className="h-2 w-2 rounded-full bg-slate-400 animate-bounce" />
            </div>
          </div>
        )}

        <div ref={endRef} />
      </div>

      {error && (
        <div
          role="alert"
          className="mx-4 mb-3 px-3.5 py-2.5 rounded-xl bg-red-50 border border-red-200 text-red-800 text-xs sm:text-sm flex items-center justify-between gap-3"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={onReset}
            className="shrink-0 inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white border border-red-200 hover:bg-red-100 text-red-900 text-xs font-medium"
          >
            <RotateCcw className="h-3 w-3" />
            Try Another URL
          </button>
        </div>
      )}

      <div className="p-4 border-t border-slate-100 bg-slate-50/50 space-y-3">
        {showStarterChips && (
          <div className="flex flex-wrap gap-2">
            {STARTER_CHIPS.map((chip) => (
              <button
                key={chip}
                type="button"
                disabled={isDisabled}
                onClick={() => onSendMessage(chip)}
                className="px-3 py-1.5 rounded-full bg-white border border-slate-200 hover:border-slate-400 hover:bg-slate-50 text-slate-700 text-xs font-medium transition-colors disabled:opacity-50"
              >
                {chip}
              </button>
            ))}
          </div>
        )}

        <form onSubmit={handleSubmit} className="flex items-center gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              turnsRemaining <= 0
                ? "Demo turn limit reached. Start a new demo to continue."
                : "Ask about services, hours, or book an appointment..."
            }
            disabled={isDisabled}
            aria-label="Chat message"
            className="flex-1 px-4 py-2.5 rounded-xl border border-slate-300 bg-white text-slate-900 placeholder:text-slate-400 text-sm focus:outline-none focus:ring-2 focus:ring-slate-900 focus:border-slate-900 disabled:bg-slate-100 disabled:text-slate-500"
          />
          <button
            type="submit"
            disabled={isDisabled || !input.trim()}
            aria-label="Send message"
            className="inline-flex items-center justify-center h-10 w-10 rounded-xl bg-slate-900 text-white hover:bg-slate-800 disabled:opacity-50 disabled:cursor-not-allowed transition-colors shrink-0"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </div>
    </section>
  );
}
