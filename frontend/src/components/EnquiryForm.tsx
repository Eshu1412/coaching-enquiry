import { useState, type FormEvent } from "react";

import { ApiClientError } from "../api/enquiries";
import type { EnquiryCreateInput } from "../types/enquiry";

interface EnquiryFormProps {
  onSubmit: (payload: EnquiryCreateInput) => Promise<void>;
}

interface FormValues {
  name: string;
  email: string;
  phone: string;
  city: string;
  course_interest: string;
  notes: string;
}

const INITIAL_VALUES: FormValues = {
  name: "",
  email: "",
  phone: "",
  city: "",
  course_interest: "",
  notes: "",
};

function validateForm(values: FormValues): Partial<Record<keyof FormValues, string>> {
  const errors: Partial<Record<keyof FormValues, string>> = {};
  const trimmedName = values.name.trim();
  const trimmedEmail = values.email.trim();
  const trimmedPhone = values.phone.trim();
  const trimmedCity = values.city.trim();

  if (trimmedName.length < 2) {
    errors.name = "Name must be at least 2 characters.";
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
    errors.email = "Enter a valid email address.";
  }
  const phoneDigits = trimmedPhone.replace(/\D/g, "");
  if (!/^\+?[\d\s().-]+$/.test(trimmedPhone) || phoneDigits.length < 7 || phoneDigits.length > 15) {
    errors.phone = "Enter a valid phone number (7–15 digits).";
  }
  if (trimmedCity.length < 2) {
    errors.city = "City must be at least 2 characters.";
  }
  return errors;
}

export function EnquiryForm({ onSubmit }: EnquiryFormProps) {
  const [values, setValues] = useState<FormValues>(INITIAL_VALUES);
  const [fieldErrors, setFieldErrors] = useState<Partial<Record<string, string>>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const updateField = (field: keyof FormValues, nextValue: string) => {
    setValues((prev) => ({ ...prev, [field]: nextValue }));
    setFieldErrors((prev) => {
      if (!prev[field]) return prev;
      const copy = { ...prev };
      delete copy[field];
      return copy;
    });
    if (formError) setFormError(null);
    if (successMessage) setSuccessMessage(null);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (isSubmitting) return;

    setFormError(null);
    setSuccessMessage(null);

    const localErrors = validateForm(values);
    if (Object.keys(localErrors).length > 0) {
      setFieldErrors(localErrors);
      return;
    }

    setIsSubmitting(true);
    try {
      await onSubmit(values);
      setValues(INITIAL_VALUES);
      setFieldErrors({});
      setSuccessMessage("Enquiry submitted and added to the tracker.");
    } catch (error) {
      if (error instanceof ApiClientError) {
        if (error.details.length > 0) {
          const mapped: Partial<Record<string, string>> = {};
          for (const item of error.details) {
            mapped[item.field] = item.message;
          }
          setFieldErrors(mapped);
        }
        setFormError(error.message);
      } else {
        setFormError("Unable to submit enquiry. Please try again.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <section className="panel form-panel" aria-labelledby="enquiry-form-heading">
      <div className="panel__header">
        <h2 id="enquiry-form-heading">New Coaching Enquiry</h2>
        <p className="panel__subtitle">
          Log prospective students and start tracking follow-ups.
        </p>
      </div>

      {formError && (
        <div className="alert alert--error" role="alert">
          {formError}
        </div>
      )}

      {successMessage && (
        <div className="alert alert--success" role="status">
          {successMessage}
        </div>
      )}

      <form className="enquiry-form" onSubmit={handleSubmit} noValidate>
        <div className="field">
          <label htmlFor="enquiry-name">
            Full Name <span aria-hidden="true">*</span>
          </label>
          <input
            id="enquiry-name"
            name="name"
            type="text"
            value={values.name}
            onChange={(e) => updateField("name", e.target.value)}
            placeholder="Aarav Sharma"
            aria-invalid={Boolean(fieldErrors.name)}
            disabled={isSubmitting}
            required
          />
          {fieldErrors.name && <p className="field__error">{fieldErrors.name}</p>}
        </div>

        <div className="field">
          <label htmlFor="enquiry-email">
            Email <span aria-hidden="true">*</span>
          </label>
          <input
            id="enquiry-email"
            name="email"
            type="email"
            value={values.email}
            onChange={(e) => updateField("email", e.target.value)}
            placeholder="aarav@example.com"
            aria-invalid={Boolean(fieldErrors.email)}
            disabled={isSubmitting}
            required
          />
          {fieldErrors.email && <p className="field__error">{fieldErrors.email}</p>}
        </div>

        <div className="field-row">
          <div className="field">
            <label htmlFor="enquiry-phone">
              Phone <span aria-hidden="true">*</span>
            </label>
            <input
              id="enquiry-phone"
              name="phone"
              type="tel"
              value={values.phone}
              onChange={(e) => updateField("phone", e.target.value)}
              placeholder="+91 98765 43210"
              aria-invalid={Boolean(fieldErrors.phone)}
              disabled={isSubmitting}
              required
            />
            {fieldErrors.phone && <p className="field__error">{fieldErrors.phone}</p>}
          </div>

          <div className="field">
            <label htmlFor="enquiry-city">
              City <span aria-hidden="true">*</span>
            </label>
            <input
              id="enquiry-city"
              name="city"
              type="text"
              value={values.city}
              onChange={(e) => updateField("city", e.target.value)}
              placeholder="Bengaluru"
              aria-invalid={Boolean(fieldErrors.city)}
              disabled={isSubmitting}
              required
            />
            {fieldErrors.city && <p className="field__error">{fieldErrors.city}</p>}
          </div>
        </div>

        <div className="field">
          <label htmlFor="enquiry-course">Course / Program Interest</label>
          <input
            id="enquiry-course"
            name="course_interest"
            type="text"
            value={values.course_interest}
            onChange={(e) => updateField("course_interest", e.target.value)}
            placeholder="e.g. System Design, UPSC, IELTS"
            aria-invalid={Boolean(fieldErrors.course_interest)}
            disabled={isSubmitting}
          />
          {fieldErrors.course_interest && (
            <p className="field__error">{fieldErrors.course_interest}</p>
          )}
        </div>

        <div className="field">
          <label htmlFor="enquiry-notes">Notes</label>
          <textarea
            id="enquiry-notes"
            name="notes"
            rows={3}
            value={values.notes}
            onChange={(e) => updateField("notes", e.target.value)}
            placeholder="Preferred timing, background, or follow-up context..."
            aria-invalid={Boolean(fieldErrors.notes)}
            disabled={isSubmitting}
          />
          {fieldErrors.notes && <p className="field__error">{fieldErrors.notes}</p>}
        </div>

        <button
          type="submit"
          className="btn btn--primary"
          disabled={isSubmitting}
        >
          {isSubmitting ? "Submitting..." : "Add Enquiry"}
        </button>
      </form>
    </section>
  );
}
