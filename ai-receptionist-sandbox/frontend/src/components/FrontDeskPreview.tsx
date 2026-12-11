import { BookingSlip } from "./BookingSlip";
import { Bubble } from "./ChatPanel";

/** Static sample of what the demo produces, so the first screen shows the payoff. */
export function FrontDeskPreview() {
  return (
    <figure
      className="mx-auto w-full max-w-md"
      aria-label="Example conversation with a booking confirmation"
    >
      <div className="rounded-[2rem] border border-cream/10 bg-forest p-4 shadow-[0_28px_56px_-30px_rgb(30_59_47/0.7)] sm:p-6">
      <div className="panel space-y-3 p-4 shadow-[0_18px_36px_-22px_rgb(0_0_0/0.55)] sm:p-5">
        <div className="flex items-center gap-2 pb-1 text-sm">
          <span className="h-2.5 w-2.5 rounded-full bg-sage ring-4 ring-sage/25" aria-hidden />
          <span className="font-medium">Bright Smile Dental</span>
          <span className="text-ink3">· 24/7 Booking Desk</span>
        </div>
        <Bubble role="user">Do you do check-ups on Saturdays?</Bubble>
        <Bubble role="assistant">
          Yes, 9:00 to 13:00. A check-up is 30 minutes. Want me to book one?
        </Bubble>
        <Bubble role="user">Saturday at 10, please. It's Sam.</Bubble>
        <div className="pt-1">
          <BookingSlip
            slip={{
              service: "Dental check-up",
              when: "Sat 14 Dec · 10:00",
              customer: "Sam",
              id: "BK-4821",
              synced: true,
            }}
          />
        </div>
      </div>
      </div>
      <figcaption className="mt-3 text-center font-mono text-xs text-ink3">
        Example conversation
      </figcaption>
    </figure>
  );
}
