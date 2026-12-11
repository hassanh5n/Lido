import { ArrowUpRight } from "lucide-react";
import { CTA_BOOKING_URL } from "../config";

function buildCtaHref(audience: "business" | "agency"): string {
  if (!CTA_BOOKING_URL || CTA_BOOKING_URL === "#") return "#";
  try {
    const url = new URL(CTA_BOOKING_URL);
    url.searchParams.set("audience", audience);
    return url.toString();
  } catch {
    const sep = CTA_BOOKING_URL.includes("?") ? "&" : "?";
    return `${CTA_BOOKING_URL}${sep}audience=${audience}`;
  }
}

export function CtaBanner() {
  return (
    <section aria-label="Get Lido for your business or agency" className="rounded-2xl bg-forest p-5 text-cream">
      <h2 className="font-display text-xl font-medium leading-snug tracking-[-0.01em]">
        Want this live on your calendar &amp; WhatsApp?
      </h2>
      <p className="mt-1.5 text-sm leading-relaxed text-cream/75">
        Flat-fee setup ($300 Web / $600 Web + WhatsApp) · Self-hosted · Live in 48 hours.
      </p>
      <div className="mt-4 flex flex-col gap-2.5">
        <a
          href={buildCtaHref("business")}
          target="_blank"
          rel="noopener noreferrer"
          className="btn btn-accent w-full justify-between whitespace-normal px-4 py-2.5 text-left"
        >
          <span>Deploy for My Business</span>
          <ArrowUpRight className="h-4 w-4 shrink-0" aria-hidden />
        </a>
        <a
          href={buildCtaHref("agency")}
          target="_blank"
          rel="noopener noreferrer"
          className="btn w-full justify-between whitespace-normal border border-cream/25 bg-transparent px-4 py-2.5 text-left text-cream hover:bg-cream/10"
        >
          <span>White-Label for Your Agency</span>
          <ArrowUpRight className="h-4 w-4 shrink-0" aria-hidden />
        </a>
      </div>
    </section>
  );
}
