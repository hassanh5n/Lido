import { useState } from "react";
import { ChevronDown, ChevronRight, Terminal } from "lucide-react";
import type { EventLogItem } from "../types";

interface EventLogProps {
  events: EventLogItem[];
}

export function EventLog({ events }: EventLogProps) {
  const [collapsedIds, setCollapsedIds] = useState<Record<string, boolean>>({});

  const toggleEvent = (id: string) => {
    setCollapsedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <section className="bg-slate-950 text-slate-100 rounded-2xl border border-slate-800 shadow-sm overflow-hidden font-mono text-xs">
      <div className="px-4 py-3 border-b border-slate-800 flex items-center justify-between gap-2 bg-slate-900/70">
        <div className="flex items-center gap-2 font-sans text-sm font-semibold text-slate-100">
          <Terminal className="h-4 w-4 text-emerald-400" />
          Live n8n Webhook &amp; Tool Log
        </div>
        <div className="flex items-center gap-1.5 text-xs font-sans text-emerald-400">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
          </span>
          Connected
        </div>
      </div>

      <div className="p-4 max-h-80 overflow-y-auto space-y-3">
        {events.length === 0 ? (
          <p className="text-slate-400 font-sans text-xs leading-relaxed py-4 text-center">
            Waiting for booking action... Try asking the receptionist to book an appointment.
          </p>
        ) : (
          events.map((evt) => {
            const isCollapsed = Boolean(collapsedIds[evt.id]);
            const isSuccess = evt.status === "success";
            const workflowMs =
              typeof evt.response?.workflow_ms === "number"
                ? `${evt.response.workflow_ms}ms`
                : null;

            return (
              <div
                key={evt.id}
                className="rounded-xl border border-slate-800 bg-slate-900/80 overflow-hidden"
              >
                <button
                  type="button"
                  onClick={() => toggleEvent(evt.id)}
                  className="w-full px-3 py-2.5 flex items-center justify-between gap-2 text-left hover:bg-slate-800/60 transition-colors"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    {isCollapsed ? (
                      <ChevronRight className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                    ) : (
                      <ChevronDown className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                    )}
                    <span className="text-sky-300 font-semibold truncate">
                      {evt.tool}
                    </span>
                    <span className="text-slate-500 text-[11px] shrink-0">
                      {evt.timestamp}
                    </span>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {workflowMs && (
                      <span className="text-slate-400 text-[11px]">
                        {workflowMs}
                      </span>
                    )}
                    <span
                      className={`px-2 py-0.5 rounded text-[11px] font-medium ${
                        isSuccess
                          ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                          : "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                      }`}
                    >
                      {isSuccess ? "200 OK" : "Fallback"}
                    </span>
                  </div>
                </button>

                {!isCollapsed && (
                  <div className="px-3 pb-3 pt-1 space-y-2 border-t border-slate-800/80">
                    <div>
                      <div className="text-[11px] text-slate-400 mb-1">
                        Request Payload
                      </div>
                      <pre className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 overflow-x-auto text-slate-200 leading-relaxed">
                        {JSON.stringify(evt.request, null, 2)}
                      </pre>
                    </div>
                    <div>
                      <div className="text-[11px] text-slate-400 mb-1">
                        Webhook / Tool Response
                      </div>
                      <pre className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 overflow-x-auto text-emerald-200 leading-relaxed">
                        {JSON.stringify(evt.response, null, 2)}
                      </pre>
                    </div>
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
