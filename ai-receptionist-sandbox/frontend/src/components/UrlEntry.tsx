import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, ArrowRight, Check, Clock, Globe, Loader2 } from "lucide-react";
import { SAMPLE_PRESETS } from "../config";
import { Brand } from "./Brand";
import { FrontDeskPreview } from "./FrontDeskPreview";
import { ThemeToggle } from "./ThemeToggle";

const LOADING_STAGES = [
  "Fetching homepage and service pages",
  "Extracting treatments, pricing and hours",
  "Wiring the n8n booking webhook",
];

const STEPS = [
  {
    title: "It reads your site",
    body: "Fetches your homepage and service pages, then pulls out treatments, pricing and opening hours.",
  },
  {
    title: "It answers like staff",
    body: "Ask about services, prices or hours. Replies come from what your website actually says.",
  },
  {
    title: "It books for real",
    body: "A booking request fires an n8n webhook that creates a calendar event. The call appears live in the log.",
  },
];

interface UrlEntryProps {
  url: string;
  onUrlChange: (url: string) => void;
  onSubmit: (url: string) => void;
  onNavigate: (path: string) => void;
  isLoading: boolean;
  error: string | null;
  rateLimitUntil: number | null;
  rateLimitWindowSeconds: number;
  onRateLimitExpired: () => void;
}

function formatCountdown(totalSeconds: number): string {
  const mins = Math.floor(totalSeconds / 60);
  const secs = totalSeconds % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function UrlEntry({
  url,
  onUrlChange,
  onSubmit,
  onNavigate,
  isLoading,
  error,
  rateLimitUntil,
  rateLimitWindowSeconds,
  onRateLimitExpired,
}: UrlEntryProps) {
  const [stage, setStage] = useState(0);
  const [secondsLeft, setSecondsLeft] = useState(() =>
    rateLimitUntil ? Math.max(0, Math.ceil((rateLimitUntil - Date.now()) / 1000)) : 0,
  );

  useEffect(() => {
    if (!rateLimitUntil) {
      setSecondsLeft(0);
      return;
    }

    const sync = () => {
      const remaining = Math.max(0, Math.ceil((rateLimitUntil - Date.now()) / 1000));
      setSecondsLeft(remaining);
      if (remaining <= 0) {
        onRateLimitExpired();
      }
    };

    sync();
    const id = window.setInterval(sync, 1000);
    return () => window.clearInterval(id);
  }, [rateLimitUntil, onRateLimitExpired]);

  // Advance through the stages once and rest on the last one, rather than looping.
  useEffect(() => {
    if (!isLoading) {
      setStage(0);
      return;
    }
    const id = window.setInterval(
      () => setStage((s) => Math.min(s + 1, LOADING_STAGES.length - 1)),
      2200,
    );
    return () => window.clearInterval(id);
  }, [isLoading]);

  const isCoolingDown = secondsLeft > 0;
  const cooldownPct =
    rateLimitWindowSeconds > 0
      ? Math.min(100, Math.max(0, (secondsLeft / rateLimitWindowSeconds) * 100))
      : 0;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (isLoading || isCoolingDown) return;
    if (!url.trim()) {
      document.getElementById("site-url")?.focus();
      return;
    }
    onSubmit(url.trim());
  };

  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#start"
        className="sr-only z-30 rounded-lg bg-ink px-3 py-2 text-sm text-paper focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to the demo form
      </a>

      <header className="glass sticky top-0 z-20 border-b border-ink/10 pt-[env(safe-area-inset-top)]">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
          <Brand onNavigate={onNavigate} />
          <ThemeToggle />
        </div>
      </header>

      <main id="start" className="flex-1">
        <section className="mx-auto grid min-h-[calc(100dvh-4rem)] max-w-6xl items-center gap-12 px-5 py-12 sm:px-8 lg:grid-cols-[1.1fr_0.9fr] lg:gap-16 lg:py-16">
          <div className="animate-rise">
            <p className="mb-3 font-mono text-xs uppercase tracking-[0.14em] text-ink3">
              Lido
            </p>
            <h1 className="font-display text-[clamp(2.5rem,5.4vw,3.75rem)] font-medium leading-[1.02] tracking-[-0.03em]">
              Answered in seconds. Booked on the spot
            </h1>
            <p className="mt-5 max-w-[34rem] text-lg leading-relaxed text-ink2">
              Paste any business URL below to test a live 24/7 booking concierge trained on its real
              services, prices, and hours, in 10 seconds.
            </p>

            <form onSubmit={handleSubmit} className="mt-8 max-w-[34rem]" noValidate>
              <label htmlFor="site-url" className="sr-only">
                Business website URL
              </label>
              <div className="flex flex-col gap-1.5 rounded-2xl border border-ink/15 bg-surface p-1.5 transition-[border-color,box-shadow] duration-200 focus-within:border-ring focus-within:shadow-[0_0_0_4px_rgb(var(--accent)/0.45)] sm:flex-row sm:items-center">
                <div className="relative flex-1">
                  <Globe
                    className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink3"
                    aria-hidden
                  />
                  <input
                    id="site-url"
                    name="url"
                    type="text"
                    inputMode="url"
                    autoComplete="url"
                    autoCapitalize="none"
                    autoCorrect="off"
                    spellCheck={false}
                    value={url}
                    onChange={(e) => onUrlChange(e.target.value)}
                    placeholder="Enter your website URL"
                    disabled={isLoading || isCoolingDown}
                    className="w-full min-w-0 bg-transparent py-3 pl-10 pr-3 text-base text-ink outline-none placeholder:text-ink3 focus-visible:outline-none disabled:text-ink3"
                  />
                </div>
                <button
                  type="submit"
                  disabled={isLoading || isCoolingDown}
                  className="btn btn-ink min-h-12 px-5 text-base"
                >
                  {isLoading ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                      Launching…
                    </>
                  ) : isCoolingDown ? (
                    <>
                      <Clock className="h-4 w-4" aria-hidden />
                      <span className="tnum">Wait {formatCountdown(secondsLeft)}</span>
                    </>
                  ) : (
                    <>
                      Launch Live Desk
                      <ArrowRight className="h-4 w-4" aria-hidden />
                    </>
                  )}
                </button>
              </div>
              <p className="mt-2.5 text-xs text-ink3">
                No signup required · Connects to Web Chat, WhatsApp &amp; Google Calendar
              </p>

              <div className="mt-5 min-h-[7.5rem]" aria-live="polite">
                {isCoolingDown && !isLoading && (
                  <div
                    role="status"
                    className="mb-4 rounded-2xl border border-warn/35 bg-surface p-4 shadow-sm"
                  >
                    <div className="flex items-start gap-3">
                      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-warn/15 text-warn">
                        <Clock className="h-4 w-4" aria-hidden />
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-baseline justify-between gap-2">
                          <p className="text-sm font-medium text-ink">
                            Hourly demo limit reached
                          </p>
                          <span className="font-mono text-xs font-medium text-warn tnum">
                            {formatCountdown(secondsLeft)} left
                          </span>
                        </div>
                        <p className="mt-1 text-xs leading-relaxed text-ink2">
                          {error || "You can launch up to 3 live site demos per hour. Your next slot unlocks automatically when the bar finishes."}
                        </p>
                        <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-sunk">
                          <div
                            className="h-full rounded-full bg-warn transition-[width] duration-1000 ease-linear"
                            style={{ width: `${cooldownPct}%` }}
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                {error && !isCoolingDown && !isLoading && (
                  <div
                    role="alert"
                    className="mb-4 rounded-2xl border border-err/25 bg-surface p-4 shadow-sm"
                  >
                    <div className="flex items-start gap-3">
                      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-err/10 text-err">
                        <AlertCircle className="h-4 w-4" aria-hidden />
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-medium text-ink">
                          We couldn&apos;t load that website
                        </p>
                        <p className="mt-1 text-xs leading-relaxed text-ink2">
                          {error}
                        </p>
                        <p className="mt-1.5 text-[11px] text-ink3">
                          Make sure the address is a public website, or test with one of the sample sites below.
                        </p>
                      </div>
                    </div>
                  </div>
                )}

                {isLoading ? (
                  <ol className="space-y-2.5">
                    {LOADING_STAGES.map((label, i) => {
                      const done = i < stage;
                      const active = i === stage;
                      return (
                        <li
                          key={label}
                          className={`flex items-center gap-3 text-sm transition-colors duration-300 ${
                            done || active ? "text-ink" : "text-ink3"
                          }`}
                        >
                          <span
                            className={`grid h-5 w-5 shrink-0 place-items-center rounded-full border ${
                              done ? "border-ok bg-ok text-surface" : "border-ink/20"
                            }`}
                          >
                            {done ? (
                              <Check className="h-3 w-3" strokeWidth={3} aria-hidden />
                            ) : active ? (
                              <Loader2 className="h-3 w-3 animate-spin text-ink3" aria-hidden />
                            ) : null}
                          </span>
                          {label}
                        </li>
                      );
                    })}
                  </ol>
                ) : (
                  <div>
                    <p className="mb-2.5 text-sm text-ink3">Or try a sample site</p>
                    <div className="flex flex-wrap gap-2">
                      {SAMPLE_PRESETS.map((preset) => (
                        <button
                          key={preset.url}
                          type="button"
                          disabled={isCoolingDown}
                          onClick={() => {
                            onUrlChange(preset.url);
                            onSubmit(preset.url);
                          }}
                          className="btn btn-ghost min-h-10 bg-surface/60"
                        >
                          {preset.label}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </form>
          </div>

          <div className="animate-rise [animation-delay:120ms]">
            <FrontDeskPreview />
          </div>
        </section>

        <section className="border-t border-ink/10">
          <div className="mx-auto grid max-w-6xl gap-10 px-5 py-14 sm:px-8 md:grid-cols-3 md:gap-0">
            {STEPS.map((step, i) => (
              <div
                key={step.title}
                className={`md:px-8 ${i === 0 ? "md:pl-0" : "md:border-l md:border-ink/10"} ${
                  i === STEPS.length - 1 ? "md:pr-0" : ""
                }`}
              >
                <h2 className="font-display text-xl font-medium tracking-[-0.01em]">{step.title}</h2>
                <p className="mt-2 text-[15px] leading-relaxed text-ink2">{step.body}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      <footer className="border-t border-ink/10 pb-[env(safe-area-inset-bottom)]">
        <div className="mx-auto max-w-6xl px-5 py-6 text-sm text-ink3 sm:px-8">
          Sandbox demo. Each session is limited to 15 turns.
        </div>
      </footer>
    </div>
  );
}
