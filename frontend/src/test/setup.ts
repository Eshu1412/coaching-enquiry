import "@testing-library/jest-dom/vitest";
import { afterEach, vi } from "vitest";
import { cleanup } from "@testing-library/react";

vi.stubEnv("VITE_API_BASE_URL", "http://127.0.0.1:8000");

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});
