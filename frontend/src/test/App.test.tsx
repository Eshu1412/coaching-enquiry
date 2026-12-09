import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "../App";
import type { Enquiry } from "../types/enquiry";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const SAMPLE_ENQUIRY: Enquiry = {
  id: 1,
  name: "Aarav Sharma",
  email: "aarav@example.com",
  phone: "+91 98765 43210",
  city: "Bengaluru",
  course_interest: "System Design",
  notes: "Prefers weekend batch",
  status: "new",
  created_at: "2026-12-09T10:00:00+00:00",
  updated_at: "2026-12-09T10:00:00+00:00",
};

describe("Coaching Enquiry & Status Tracker", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows loading state then empty state when no enquiries exist", async () => {
    let resolveFetch!: (resp: Response) => void;
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(
      () =>
        new Promise<Response>((resolve) => {
          resolveFetch = resolve;
        })
    );

    render(<App />);
    expect(screen.getByText(/loading enquiries/i)).toBeInTheDocument();

    resolveFetch(jsonResponse({ items: [], total: 0 }));

    await waitFor(() => {
      expect(screen.getByText(/no enquiries yet/i)).toBeInTheDocument();
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("shows error state on fetch failure and recovers on retry", async () => {
    const user = userEvent.setup();
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        jsonResponse(
          { error: { code: "INTERNAL_ERROR", message: "Database temporarily unavailable" } },
          500
        )
      )
      .mockResolvedValueOnce(jsonResponse({ items: [SAMPLE_ENQUIRY], total: 1 }));

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/could not load enquiries/i)).toBeInTheDocument();
      expect(screen.getByText(/database temporarily unavailable/i)).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /try again/i }));

    await waitFor(() => {
      expect(screen.getByText("Aarav Sharma")).toBeInTheDocument();
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("creates an enquiry, surfaces backend errors, filters, and updates status", async () => {
    const user = userEvent.setup();
    const updatedEnquiry: Enquiry = { ...SAMPLE_ENQUIRY, status: "demo_booked" };

    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }))
      .mockResolvedValueOnce(jsonResponse(SAMPLE_ENQUIRY, 201))
      .mockResolvedValueOnce(jsonResponse({ items: [SAMPLE_ENQUIRY], total: 1 }))
      .mockResolvedValueOnce(jsonResponse(updatedEnquiry, 200))
      .mockResolvedValueOnce(jsonResponse({ items: [updatedEnquiry], total: 1 }));

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/no enquiries yet/i)).toBeInTheDocument();
    });

    const formSection = screen.getByRole("region", { name: /new coaching enquiry/i });
    const form = within(formSection);

    await user.type(form.getByLabelText(/full name/i), "Aarav Sharma");
    await user.type(form.getByLabelText(/^email/i), "aarav@example.com");
    await user.type(form.getByLabelText(/^phone/i), "+91 98765 43210");
    await user.type(form.getByLabelText(/^city/i), "Bengaluru");
    await user.type(form.getByLabelText(/course \/ program interest/i), "System Design");

    await user.click(form.getByRole("button", { name: /add enquiry/i }));

    await waitFor(() => {
      expect(screen.getByText(/enquiry submitted/i)).toBeInTheDocument();
      expect(screen.getByText("Aarav Sharma")).toBeInTheDocument();
    });

    const rowStatusSelect = screen.getByLabelText(/update status for aarav sharma/i);
    await user.selectOptions(rowStatusSelect, "demo_booked");

    await waitFor(() => {
      expect(screen.getByText(/updated aarav sharma to demo booked/i)).toBeInTheDocument();
    });

    const filterRegion = within(
      screen.getByRole("search", { name: /filter enquiries/i })
    );
    await user.selectOptions(filterRegion.getByLabelText(/^status$/i), "demo_booked");

    await waitFor(() => {
      expect(fetchMock).toHaveBeenLastCalledWith(
        "http://127.0.0.1:8000/enquiries?status=demo_booked",
        expect.objectContaining({ method: "GET" })
      );
    });
  });

  it("displays clean backend field validation error details on POST 422", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }))
      .mockResolvedValueOnce(
        jsonResponse(
          {
            error: {
              code: "VALIDATION_ERROR",
              message: "Request validation failed",
              details: [{ field: "city", message: "City must contain alphabetic characters" }],
            },
          },
          422
        )
      );

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/no enquiries yet/i)).toBeInTheDocument();
    });

    const form = within(
      screen.getByRole("region", { name: /new coaching enquiry/i })
    );

    await user.type(form.getByLabelText(/full name/i), "Priya Nair");
    await user.type(form.getByLabelText(/^email/i), "priya@example.com");
    await user.type(form.getByLabelText(/^phone/i), "9876543210");
    await user.type(form.getByLabelText(/^city/i), "12345");
    await user.click(form.getByRole("button", { name: /add enquiry/i }));

    await waitFor(() => {
      expect(screen.getByText("Request validation failed")).toBeInTheDocument();
      expect(screen.getByText("City must contain alphabetic characters")).toBeInTheDocument();
    });
  });

  it("filters by city, shows filtered empty state, and clears filters", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse({ items: [SAMPLE_ENQUIRY], total: 1 }))
      .mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }))
      .mockResolvedValueOnce(jsonResponse({ items: [SAMPLE_ENQUIRY], total: 1 }));

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("Aarav Sharma")).toBeInTheDocument();
    });

    const filterRegion = within(
      screen.getByRole("search", { name: /filter enquiries/i })
    );
    await user.type(filterRegion.getByLabelText(/city/i), "Jaipur");

    await waitFor(() => {
      expect(screen.getByText(/no matching enquiries found/i)).toBeInTheDocument();
    });

    await user.click(
      within(screen.getByRole("status")).getByRole("button", {
        name: /clear filters/i,
      })
    );

    await waitFor(() => {
      expect(screen.getByText("Aarav Sharma")).toBeInTheDocument();
    });
  });
});
