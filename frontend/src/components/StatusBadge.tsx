import { ENQUIRY_STATUSES, type EnquiryStatus } from "../types/enquiry";

const STATUS_LABELS: Record<EnquiryStatus, string> = Object.fromEntries(
  ENQUIRY_STATUSES.map((item) => [item.value, item.label])
) as Record<EnquiryStatus, string>;

interface StatusBadgeProps {
  status: EnquiryStatus;
}

export function StatusBadge({ status }: StatusBadgeProps) {
  return (
    <span className={`status-badge status-badge--${status}`}>
      <span className="status-badge__dot" aria-hidden="true" />
      {STATUS_LABELS[status]}
    </span>
  );
}
