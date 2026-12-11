import { ArrowUpRight } from "lucide-react";
import { CTA_BOOKING_URL } from "../config";

export function CtaBanner() {
  return (
    <section aria-label="Get this for your business" className="rounded-2xl bg-forest p-5 text-cream">
      <h2 className="font-display text-xl font-medium leading-snug tracking-[-0.01em]">
        Want this on your WhatsApp and Google Calendar?
      </h2>
      <p className="mt-1.5 text-sm leading-relaxed text-cream/75">
        Self-hosted Docker and n8n build. Fixed setup, with optional monthly monitoring.
      </p>
      <a
        href={CTA_BOOKING_URL}
        target="_blank"
        rel="noopener noreferrer"
        className="btn btn-accent mt-4"
      >
        Book a 10-minute setup call
        <ArrowUpRight className="h-4 w-4" aria-hidden />
      </a>
    </section>
  );
}
