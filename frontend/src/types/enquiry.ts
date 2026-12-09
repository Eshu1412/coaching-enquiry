export type EnquiryStatus =
  | "new"
  | "contacted"
  | "demo_booked"
  | "closed"
  | "lost";

export const ENQUIRY_STATUSES: ReadonlyArray<{
  value: EnquiryStatus;
  label: string;
}> = [
  { value: "new", label: "New" },
  { value: "contacted", label: "Contacted" },
  { value: "demo_booked", label: "Demo Booked" },
  { value: "closed", label: "Closed" },
  { value: "lost", label: "Lost" },
];

export interface Enquiry {
  id: number;
  name: string;
  email: string;
  phone: string;
  city: string;
  course_interest: string | null;
  notes: string | null;
  status: EnquiryStatus;
  created_at: string;
  updated_at: string;
}

export interface EnquiryCreateInput {
  name: string;
  email: string;
  phone: string;
  city: string;
  course_interest?: string;
  notes?: string;
}

export interface EnquiryFilters {
  status?: EnquiryStatus | "";
  city?: string;
}

export interface EnquiryListResponse {
  items: Enquiry[];
  total: number;
}

export interface ApiErrorDetail {
  field: string;
  message: string;
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: ApiErrorDetail[];
  };
}
