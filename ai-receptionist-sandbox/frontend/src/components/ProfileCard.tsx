import { Clock, MapPin, Phone } from "lucide-react";
import type { BusinessProfile } from "../types";

const NOT_LISTED = "Not listed";

function Row({ icon: Icon, label, value }: { icon: typeof Clock; label: string; value: string }) {
  const missing = !value || value === NOT_LISTED;
  return (
    <div className="flex items-start gap-3 py-2.5">
      <Icon className="mt-0.5 h-4 w-4 shrink-0 text-ink3" strokeWidth={1.5} aria-hidden />
      <dt className="sr-only">{label}</dt>
      <dd className={`min-w-0 whitespace-pre-line break-words text-sm leading-snug ${missing ? "text-ink3" : "text-ink"}`}>
        {missing ? NOT_LISTED : value}
      </dd>
    </div>
  );
}

export function ProfileCard({
  profile,
  warnings = [],
}: {
  profile: BusinessProfile;
  warnings?: string[];
}) {
  return (
    <section aria-label="What the receptionist learned" className="panel overflow-hidden">
      <div className="px-5 pb-1 pt-4">
        <p className="text-sm text-ink3">What it learned from the site</p>
        <div className="mt-1 flex items-baseline justify-between gap-3">
          <h2 className="min-w-0 font-display text-2xl font-medium leading-tight tracking-[-0.015em]">
            {profile.business_name}
          </h2>
          <span className="shrink-0 text-sm text-ink2">{profile.business_type}</span>
        </div>
      </div>

      {warnings.length > 0 && (
        <div role="status" className="mx-4 mb-3 rounded-xl border border-warn/25 bg-warn/5 px-3 py-2.5">
          <p className="text-xs font-medium text-ink">Scrape notes</p>
          <ul className="mt-1 list-inside list-disc space-y-1 text-xs leading-relaxed text-ink2">
            {warnings.map((warning, i) => <li key={`${i}-${warning}`}>{warning}</li>)}
          </ul>
        </div>
      )}

      <dl className="divide-y divide-ink/10 px-5 pb-1">
        <Row icon={MapPin} label="Location" value={profile.location} />
        <Row icon={Clock} label="Opening hours" value={profile.opening_hours} />
        <Row icon={Phone} label="Contact" value={profile.contact_info} />
      </dl>

      <div className="border-t border-ink/10 px-5 pb-2 pt-4">
        <h3 className="flex items-baseline gap-2 text-sm font-medium">
          Services
          <span className="font-mono text-xs font-normal text-ink3 tnum">{profile.services.length}</span>
        </h3>

        {profile.services.length === 0 ? (
          <p className="py-4 text-sm text-ink3">No services were extracted from the available page content.</p>
        ) : (
          <ul className="-mx-1 mt-1 max-h-56 divide-y divide-ink/10 overflow-y-auto px-1">
            {profile.services.map((s, i) => (
              <li
                key={`${s.name}-${i}`}
                title={[
                  s.category,
                  ...(s.options ?? []).map((o) => `${o.label ? o.label + ": " : ""}${o.price}`),
                  s.includes?.length ? `Includes: ${s.includes.join(", ")}` : "",
                  s.notes,
                ]
                  .filter(Boolean)
                  .join("\n")}
                className="flex items-baseline justify-between gap-4 py-2.5 text-sm"
              >
                <span className="min-w-0 text-ink">{s.name}</span>
                <span className="flex shrink-0 items-baseline gap-3 tnum">
                  {s.duration !== NOT_LISTED && <span className="text-ink3">{s.duration}</span>}
                  <span className="font-medium text-ink">{s.price}</span>
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
