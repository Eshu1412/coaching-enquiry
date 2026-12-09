import { ENQUIRY_STATUSES, type Enquiry, type EnquiryStatus } from "../types/enquiry";
import { StatusBadge } from "./StatusBadge";

interface EnquiryListProps {
  enquiries: Enquiry[];
  isLoading: boolean;
  errorMessage: string | null;
  hasActiveFilters: boolean;
  updatingIds: ReadonlySet<number>;
  onRetry: () => void;
  onClearFilters: () => void;
  onStatusChange: (id: number, nextStatus: EnquiryStatus) => Promise<void>;
}

function formatDateTime(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) {
    return iso;
  }
  return parsed.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function EnquiryList({
  enquiries,
  isLoading,
  errorMessage,
  hasActiveFilters,
  updatingIds,
  onRetry,
  onClearFilters,
  onStatusChange,
}: EnquiryListProps) {
  if (isLoading && enquiries.length === 0) {
    return (
      <div className="state-box state-box--loading" role="status" aria-live="polite">
        <div className="spinner" aria-hidden="true" />
        <p className="state-box__title">Loading enquiries...</p>
        <p className="state-box__desc">Fetching the latest coaching leads.</p>
      </div>
    );
  }

  if (errorMessage && enquiries.length === 0) {
    return (
      <div className="state-box state-box--error" role="alert">
        <p className="state-box__title">Could not load enquiries</p>
        <p className="state-box__desc">{errorMessage}</p>
        <button type="button" className="btn btn--secondary" onClick={onRetry}>
          Try again
        </button>
      </div>
    );
  }

  if (enquiries.length === 0) {
    return (
      <div className="state-box state-box--empty" role="status">
        <p className="state-box__title">
          {hasActiveFilters ? "No matching enquiries found" : "No enquiries yet"}
        </p>
        <p className="state-box__desc">
          {hasActiveFilters
            ? "Try broadening your city query or clearing the status filter."
            : "Submit the form to log your first coaching enquiry."}
        </p>
        {hasActiveFilters && (
          <button type="button" className="btn btn--secondary" onClick={onClearFilters}>
            Clear filters
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="enquiry-list-wrapper">
      {errorMessage && (
        <div className="alert alert--error" role="alert">
          <span>{errorMessage}</span>
          <button type="button" className="btn btn--ghost btn--sm" onClick={onRetry}>
            Retry
          </button>
        </div>
      )}

      {isLoading && (
        <div className="inline-loading" role="status" aria-live="polite">
          Updating results...
        </div>
      )}

      <ul className="enquiry-list" aria-label="Coaching enquiries">
        {enquiries.map((item) => {
          const isUpdating = updatingIds.has(item.id);
          return (
            <li key={item.id} className="enquiry-card">
              <div className="enquiry-card__top">
                <div className="enquiry-card__identity">
                  <div className="enquiry-card__title-row">
                    <h3>{item.name}</h3>
                    <StatusBadge status={item.status} />
                  </div>
                  <p className="enquiry-card__meta">
                    <span>{item.city}</span>
                    {item.course_interest && (
                      <>
                        <span aria-hidden="true">•</span>
                        <span>{item.course_interest}</span>
                      </>
                    )}
                  </p>
                </div>

                <div className="enquiry-card__status-control">
                  <label htmlFor={`status-select-${item.id}`}>Status</label>
                  <select
                    id={`status-select-${item.id}`}
                    aria-label={`Update status for ${item.name}`}
                    value={item.status}
                    disabled={isUpdating}
                    onChange={(e) =>
                      void onStatusChange(item.id, e.target.value as EnquiryStatus)
                    }
                  >
                    {ENQUIRY_STATUSES.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                  {isUpdating && <span className="saving-text">Saving...</span>}
                </div>
              </div>

              <div className="enquiry-card__details">
                <a href={`mailto:${item.email}`}>{item.email}</a>
                <span aria-hidden="true">·</span>
                <span>{item.phone}</span>
              </div>

              {item.notes && <p className="enquiry-card__notes">{item.notes}</p>}

              <div className="enquiry-card__footer">
                <span>ID #{item.id}</span>
                <span>Updated {formatDateTime(item.updated_at)}</span>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
