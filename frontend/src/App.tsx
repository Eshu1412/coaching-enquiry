import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  ApiClientError,
  createEnquiry,
  fetchEnquiries,
  updateEnquiryStatus,
} from "./api/enquiries";
import { EnquiryForm } from "./components/EnquiryForm";
import { EnquiryList } from "./components/EnquiryList";
import { FilterBar } from "./components/FilterBar";
import {
  ENQUIRY_STATUSES,
  type Enquiry,
  type EnquiryCreateInput,
  type EnquiryStatus,
} from "./types/enquiry";
import "./App.css";

export function App() {
  const [enquiries, setEnquiries] = useState<Enquiry[]>([]);
  const [statusFilter, setStatusFilter] = useState<EnquiryStatus | "">("");
  const [cityFilter, setCityFilter] = useState("");
  const [debouncedCity, setDebouncedCity] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [actionBanner, setActionBanner] = useState<string | null>(null);
  const [updatingIds, setUpdatingIds] = useState<Set<number>>(new Set());
  const requestSeqRef = useRef(0);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedCity(cityFilter.trim());
    }, 220);
    return () => window.clearTimeout(timer);
  }, [cityFilter]);

  const loadEnquiries = useCallback(
    async (signal?: AbortSignal) => {
      const requestSeq = ++requestSeqRef.current;
      setIsLoading(true);
      setErrorMessage(null);
      try {
        const result = await fetchEnquiries(
          { status: statusFilter, city: debouncedCity },
          signal
        );
        if (requestSeq === requestSeqRef.current) {
          setEnquiries(result.items);
        }
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") {
          return;
        }
        if (requestSeq === requestSeqRef.current) {
          if (error instanceof ApiClientError) {
            setErrorMessage(error.message);
          } else {
            setErrorMessage("Unexpected error loading enquiries.");
          }
        }
      } finally {
        if (!signal?.aborted && requestSeq === requestSeqRef.current) {
          setIsLoading(false);
        }
      }
    },
    [statusFilter, debouncedCity]
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadEnquiries(controller.signal);
    return () => controller.abort();
  }, [loadEnquiries]);

  const handleCreateEnquiry = async (payload: EnquiryCreateInput) => {
    await createEnquiry(payload);
    setActionBanner(null);
    await loadEnquiries();
  };

  const handleStatusChange = async (id: number, nextStatus: EnquiryStatus) => {
    setErrorMessage(null);
    setActionBanner(null);
    setUpdatingIds((prev) => new Set(prev).add(id));
    try {
      const updated = await updateEnquiryStatus(id, nextStatus);
      setEnquiries((prev) => {
        if (statusFilter && updated.status !== statusFilter) {
          return prev.filter((item) => item.id !== id);
        }
        return prev.map((item) => (item.id === id ? updated : item));
      });
      const label =
        ENQUIRY_STATUSES.find((s) => s.value === updated.status)?.label ??
        updated.status;
      setActionBanner(`Updated ${updated.name} to ${label}.`);
    } catch (error) {
      if (error instanceof ApiClientError) {
        setErrorMessage(error.message);
      } else {
        setErrorMessage("Failed to update enquiry status.");
      }
    } finally {
      setUpdatingIds((prev) => {
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
    }
  };

  const handleClearFilters = () => {
    setStatusFilter("");
    setCityFilter("");
    setDebouncedCity("");
  };

  const statusCounts = useMemo(() => {
    const counts: Record<EnquiryStatus, number> = {
      new: 0,
      contacted: 0,
      demo_booked: 0,
      closed: 0,
      lost: 0,
    };
    for (const item of enquiries) {
      counts[item.status] += 1;
    }
    return counts;
  }, [enquiries]);

  const hasActiveFilters = Boolean(statusFilter || debouncedCity);

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <p className="app-eyebrow">Admissions &amp; Lead Pipeline</p>
          <h1>Coaching Enquiry &amp; Status Tracker</h1>
        </div>
        <div className="summary-strip" aria-label="Visible enquiry counts">
          <div className="summary-pill">
            <span className="summary-pill__count">{enquiries.length}</span>
            <span className="summary-pill__label">Shown</span>
          </div>
          {ENQUIRY_STATUSES.map((item) => (
            <button
              key={item.value}
              type="button"
              className={`summary-pill summary-pill--clickable ${
                statusFilter === item.value ? "summary-pill--active" : ""
              }`}
              onClick={() =>
                setStatusFilter((prev) =>
                  prev === item.value ? "" : item.value
                )
              }
            >
              <span className="summary-pill__count">
                {statusCounts[item.value]}
              </span>
              <span className="summary-pill__label">{item.label}</span>
            </button>
          ))}
        </div>
      </header>

      <main className="app-grid">
        <aside className="app-grid__sidebar">
          <EnquiryForm onSubmit={handleCreateEnquiry} />
        </aside>

        <section className="panel list-panel" aria-labelledby="enquiry-list-heading">
          <div className="panel__header">
            <h2 id="enquiry-list-heading">Enquiry Pipeline</h2>
            <p className="panel__subtitle">
              Filter by status or city and update lead progress inline.
            </p>
          </div>

          <FilterBar
            status={statusFilter}
            city={cityFilter}
            onStatusChange={setStatusFilter}
            onCityChange={setCityFilter}
            onClear={handleClearFilters}
            onRefresh={() => void loadEnquiries()}
            isLoading={isLoading}
          />

          {actionBanner && (
            <div className="alert alert--info" role="status">
              {actionBanner}
            </div>
          )}

          <EnquiryList
            enquiries={enquiries}
            isLoading={isLoading}
            errorMessage={errorMessage}
            hasActiveFilters={hasActiveFilters}
            updatingIds={updatingIds}
            onRetry={() => void loadEnquiries()}
            onClearFilters={handleClearFilters}
            onStatusChange={handleStatusChange}
          />
        </section>
      </main>
    </div>
  );
}

export default App;
