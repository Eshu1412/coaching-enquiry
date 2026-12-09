import type {
  ApiErrorDetail,
  ApiErrorEnvelope,
  Enquiry,
  EnquiryCreateInput,
  EnquiryFilters,
  EnquiryListResponse,
  EnquiryStatus,
} from "../types/enquiry";

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: ApiErrorDetail[];

  constructor(
    message: string,
    status = 0,
    code = "REQUEST_FAILED",
    details: ApiErrorDetail[] = []
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

function getApiBaseUrl(): string {
  const raw = import.meta.env.VITE_API_BASE_URL;
  if (!raw || !raw.trim()) {
    throw new ApiClientError(
      "Frontend configuration error: VITE_API_BASE_URL is missing in .env.",
      0,
      "CONFIG_ERROR"
    );
  }
  return raw.trim().replace(/\/+$/, "");
}

async function parseErrorResponse(response: Response): Promise<ApiClientError> {
  try {
    const data = (await response.json()) as Partial<ApiErrorEnvelope>;
    if (data && data.error) {
      return new ApiClientError(
        data.error.message || `Request failed (${response.status})`,
        response.status,
        data.error.code || "API_ERROR",
        data.error.details ?? []
      );
    }
  } catch {
    // Non-JSON error body fallback
  }
  return new ApiClientError(
    `Request failed with status ${response.status}`,
    response.status,
    "HTTP_ERROR"
  );
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const baseUrl = getApiBaseUrl();
  let response: Response;
  try {
    response = await fetch(`${baseUrl}${path}`, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...(init?.headers ?? {}),
      },
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiClientError(
      "Unable to reach the backend server. Please verify the API is running.",
      0,
      "NETWORK_ERROR"
    );
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  return (await response.json()) as T;
}

export async function fetchEnquiries(
  filters: EnquiryFilters,
  signal?: AbortSignal
): Promise<EnquiryListResponse> {
  const params = new URLSearchParams();
  if (filters.status) {
    params.set("status", filters.status);
  }
  if (filters.city && filters.city.trim()) {
    params.set("city", filters.city.trim());
  }
  const query = params.toString();
  return requestJson<EnquiryListResponse>(
    `/enquiries${query ? `?${query}` : ""}`,
    { method: "GET", signal }
  );
}

export async function createEnquiry(
  payload: EnquiryCreateInput
): Promise<Enquiry> {
  const body: Record<string, string> = {
    name: payload.name.trim(),
    email: payload.email.trim(),
    phone: payload.phone.trim(),
    city: payload.city.trim(),
  };
  if (payload.course_interest?.trim()) {
    body.course_interest = payload.course_interest.trim();
  }
  if (payload.notes?.trim()) {
    body.notes = payload.notes.trim();
  }

  return requestJson<Enquiry>("/enquiries", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updateEnquiryStatus(
  id: number,
  status: EnquiryStatus
): Promise<Enquiry> {
  return requestJson<Enquiry>(`/enquiries/${id}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}
