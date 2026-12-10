import { CalendarCheck, ExternalLink } from "lucide-react";
import { CTA_BOOKING_URL } from "../config";

export function CtaBanner() {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-start gap-3">
        <div className="h-9 w-9 rounded-xl bg-slate-900 text-white flex items-center justify-center shrink-0">
          <CalendarCheck className="h-4 w-4" />
        </div>
        <div className="flex-1 min-w-0">
          <h3 className="text-sm font-semibold text-slate-900">
            Want this deployed on your WhatsApp + Google Calendar?
          </h3>
          <p className="text-xs text-slate-600 mt-1">
            Self-hosted Docker/n8n build &bull; Fixed setup + optional monthly monitoring.
          </p>
          <a
            href={CTA_BOOKING_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-3 inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium transition-colors"
          >
            Book a 10-Min Setup Call
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>
    </section>
  );
}
