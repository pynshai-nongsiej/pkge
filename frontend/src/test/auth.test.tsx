import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";

vi.mock("@/services/api", () => {
  class ApiError extends Error {
    status: number;
    detail: unknown;
    constructor(status: number, detail: unknown, message: string) {
      super(message);
      this.name = "ApiError";
      this.status = status;
      this.detail = detail;
    }
  }
  return {
    ApiError,
    api: {
      login: vi.fn(),
      register: vi.fn(),
      me: vi.fn(),
      logout: vi.fn(),
    },
    getToken: vi.fn(() => null),
    setToken: vi.fn(),
  };
});

import { ApiError, api } from "@/services/api";
import { useAuthStore } from "@/store/auth";
import { LoginPage } from "@/pages/LoginPage";

const USER = {
  id: "user-1",
  email: "ada@example.com",
  display_name: "Ada",
  is_active: true,
  created_at: "2026-01-01T00:00:00Z",
};

beforeEach(() => {
  vi.clearAllMocks();
  useAuthStore.setState({ user: null, token: null, status: "anonymous", error: null });
});

describe("auth store", () => {
  it("stores the user and token on successful login", async () => {
    vi.mocked(api.login).mockResolvedValue({
      access_token: "token-abc",
      token_type: "bearer",
      expires_at: "2030-01-01T00:00:00Z",
      user: USER,
    });
    await useAuthStore.getState().login("ada@example.com", "password123");
    const state = useAuthStore.getState();
    expect(state.status).toBe("authenticated");
    expect(state.user?.email).toBe("ada@example.com");
    expect(state.token).toBe("token-abc");
  });

  it("surfaces an error and rethrows on failed login", async () => {
    vi.mocked(api.login).mockRejectedValue(new ApiError(401, null, "Invalid email or password"));
    await expect(useAuthStore.getState().login("ada@example.com", "wrong")).rejects.toBeTruthy();
    const state = useAuthStore.getState();
    expect(state.status).toBe("anonymous");
    expect(state.error).toBe("Invalid email or password");
  });
});

describe("LoginPage", () => {
  it("submits trimmed credentials", async () => {
    vi.mocked(api.login).mockResolvedValue({
      access_token: "token-abc",
      token_type: "bearer",
      expires_at: "2030-01-01T00:00:00Z",
      user: USER,
    });
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    );
    await user.type(screen.getByLabelText("Email"), "  ada@example.com  ");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    await waitFor(() =>
      expect(api.login).toHaveBeenCalledWith({ email: "ada@example.com", password: "password123" }),
    );
  });

  it("shows the store error message", async () => {
    useAuthStore.setState({ error: "Invalid email or password" });
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    );
    expect(screen.getByText("Invalid email or password")).toBeInTheDocument();
  });
});
