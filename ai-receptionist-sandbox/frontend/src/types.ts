export interface ServiceItem {
  name: string;
  duration: string;
  price: string;
}

export interface BusinessProfile {
  business_name: string;
  business_type: string;
  location: string;
  opening_hours: string;
  contact_info: string;
  services: ServiceItem[];
}

export interface IngestResponse {
  session_id: string;
  url: string;
  pages_scraped: number;
  scrape_ms: number;
  profile: BusinessProfile;
}

export interface EventLogItem {
  id: string;
  timestamp: string;
  type: string;
  tool: string;
  request: Record<string, unknown>;
  response: Record<string, unknown>;
  status: string;
}

export interface ChatResponse {
  reply: string;
  turns_remaining: number;
  events: EventLogItem[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  /** Set when this reply triggered a successful booking tool call. */
  bookingEventId?: string;
}
