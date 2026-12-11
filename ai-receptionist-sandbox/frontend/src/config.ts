export interface SamplePreset {
  label: string;
  url: string;
}

export const SAMPLE_PRESETS: SamplePreset[] = [
  {
    label: "Dental Clinic Demo",
    url: "https://www.bupa.co.uk/dental/dental-care/treatments",
  },
  {
    label: "Physio & Wellness Demo",
    url: "https://www.nuffieldhealth.com/physiotherapy",
  },
  {
    label: "Quick Example Site",
    url: "https://example.com",
  },
];

export const CTA_BOOKING_URL = import.meta.env.VITE_CTA_BOOKING_URL || "#";

export const MAX_TURNS = 15;
