import { Building2, Clock, MapPin, Phone, Tag } from "lucide-react";
import type { BusinessProfile } from "../types";

interface ProfileCardProps {
  profile: BusinessProfile;
}

export function ProfileCard({ profile }: ProfileCardProps) {
  return (
    <section className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-100 flex items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 text-xs font-medium text-emerald-700 mb-1">
            <Building2 className="h-3.5 w-3.5" />
            Extracted Site Profile
          </div>
          <h2 className="text-lg font-semibold text-slate-900 leading-snug">
            {profile.business_name}
          </h2>
        </div>
        <span className="shrink-0 px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 text-xs font-medium">
          {profile.business_type}
        </span>
      </div>

      <div className="p-5 space-y-3 text-sm">
        <div className="flex items-start gap-2.5 text-slate-600">
          <MapPin className="h-4 w-4 text-slate-400 shrink-0 mt-0.5" />
          <span>{profile.location}</span>
        </div>
        <div className="flex items-start gap-2.5 text-slate-600">
          <Clock className="h-4 w-4 text-slate-400 shrink-0 mt-0.5" />
          <span>{profile.opening_hours}</span>
        </div>
        <div className="flex items-start gap-2.5 text-slate-600">
          <Phone className="h-4 w-4 text-slate-400 shrink-0 mt-0.5" />
          <span>{profile.contact_info}</span>
        </div>

        <div className="pt-3 border-t border-slate-100">
          <div className="flex items-center justify-between mb-2.5">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
              <Tag className="h-3.5 w-3.5" />
              Services ({profile.services.length})
            </span>
          </div>

          {profile.services.length === 0 ? (
            <p className="text-xs text-slate-500 italic">
              No structured service items listed on scraped pages.
            </p>
          ) : (
            <div className="max-h-52 overflow-y-auto pr-1 space-y-2">
              {profile.services.map((service, idx) => (
                <div
                  key={`${service.name}-${idx}`}
                  className="flex items-center justify-between gap-3 px-3 py-2 rounded-lg bg-slate-50 border border-slate-100"
                >
                  <span className="font-medium text-slate-800 text-xs sm:text-sm">
                    {service.name}
                  </span>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {service.duration !== "Not listed" && (
                      <span className="px-2 py-0.5 rounded bg-white border border-slate-200 text-slate-600 text-xs">
                        {service.duration}
                      </span>
                    )}
                    <span className="px-2 py-0.5 rounded bg-emerald-50 border border-emerald-200 text-emerald-800 font-medium text-xs">
                      {service.price}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
