import { ENQUIRY_STATUSES, type EnquiryStatus } from "../types/enquiry";

interface FilterBarProps {
  status: EnquiryStatus | "";
  city: string;
  onStatusChange: (status: EnquiryStatus | "") => void;
  onCityChange: (city: string) => void;
  onClear: () => void;
  onRefresh: () => void;
  isLoading: boolean;
}

export function FilterBar({
  status,
  city,
  onStatusChange,
  onCityChange,
  onClear,
  onRefresh,
  isLoading,
}: FilterBarProps) {
  const hasFilters = Boolean(status || city.trim());

  return (
    <div className="filter-bar" role="search" aria-label="Filter enquiries">
      <div className="filter-bar__controls">
        <div className="filter-field">
          <label htmlFor="filter-status">Status</label>
          <select
            id="filter-status"
            value={status}
            onChange={(e) => onStatusChange(e.target.value as EnquiryStatus | "")}
          >
            <option value="">All statuses</option>
            {ENQUIRY_STATUSES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div className="filter-field filter-field--grow">
          <label htmlFor="filter-city">City</label>
          <input
            id="filter-city"
            type="search"
            value={city}
            onChange={(e) => onCityChange(e.target.value)}
            placeholder="Search by city (e.g. Bengaluru)"
          />
        </div>
      </div>

      <div className="filter-bar__actions">
        {hasFilters && (
          <button type="button" className="btn btn--ghost" onClick={onClear}>
            Clear filters
          </button>
        )}
        <button
          type="button"
          className="btn btn--secondary"
          onClick={onRefresh}
          disabled={isLoading}
        >
          {isLoading ? "Loading..." : "Refresh"}
        </button>
      </div>
    </div>
  );
}
