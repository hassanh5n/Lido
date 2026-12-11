import { useState } from "react";
import { ChevronRight } from "lucide-react";
import type { EventLogItem } from "../types";

function Json({ label, data, tone }: { label: string; data: unknown; tone: string }) {
  return (
    <div>
      <p className="mb-1.5 font-sans text-xs text-log-mute">{label}</p>
      <pre className={`overflow-x-auto rounded-lg bg-log p-3 text-[12px] leading-relaxed ${tone}`}>
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}

export function EventLog({ events }: { events: EventLogItem[] }) {
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});

  return (
    <section
      aria-label="Live webhook and tool log"
      className="overflow-hidden rounded-2xl border border-log-line bg-log font-mono text-xs text-log-text"
    >
      <div className="flex items-center justify-between gap-3 border-b border-log-line px-4 py-3 font-sans">
        <h2 className="text-sm font-medium">Webhook and tool log</h2>
        <span className="flex items-center gap-2 text-xs text-log-mute">
          <span className="h-1.5 w-1.5 rounded-full bg-log-ok" aria-hidden />
          Connected
        </span>
      </div>

      <div className="max-h-80 space-y-2 overflow-y-auto p-3" aria-live="polite">
        {events.length === 0 ? (
          <p className="px-2 py-5 text-center font-sans text-sm leading-relaxed text-log-mute">
            Nothing yet. Ask the receptionist to book an appointment and the n8n call lands here.
          </p>
        ) : (
          events.map((evt) => {
            const open = !collapsed[evt.id];
            const ok = evt.status === "success";
            const ms = typeof evt.response?.workflow_ms === "number" ? `${evt.response.workflow_ms} ms` : null;
            return (
              <div key={evt.id} className="overflow-hidden rounded-xl border border-log-line bg-log-raised">
                <button
                  type="button"
                  aria-expanded={open}
                  onClick={() => setCollapsed((c) => ({ ...c, [evt.id]: open }))}
                  className="flex min-h-11 w-full items-center justify-between gap-3 px-3 text-left transition-colors duration-150 hover:bg-white/5"
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <ChevronRight
                      className={`h-3.5 w-3.5 shrink-0 text-log-mute transition-transform duration-200 ease-out ${open ? "rotate-90" : ""}`}
                      aria-hidden
                    />
                    <span className="truncate font-medium text-log-key">{evt.tool}</span>
                    <span className="shrink-0 text-[11px] text-log-mute tnum">{evt.timestamp}</span>
                  </span>
                  <span className="flex shrink-0 items-center gap-3 text-[11px]">
                    {ms && <span className="text-log-mute tnum">{ms}</span>}
                    <span className={`flex items-center gap-1.5 ${ok ? "text-log-ok" : "text-log-key"}`}>
                      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden />
                      {ok ? "200 OK" : "Fallback"}
                    </span>
                  </span>
                </button>

                {open && (
                  <div className="space-y-3 border-t border-log-line p-3">
                    <Json label="Request payload" data={evt.request} tone="text-log-text" />
                    <Json label="Webhook response" data={evt.response} tone="text-log-ok" />
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}
