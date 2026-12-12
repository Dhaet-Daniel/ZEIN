import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { LoginPage } from "../pages/LoginPage";

const loginMock = vi.fn();
vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ token: null, login: loginMock }),
}));
const navigateMock = vi.fn();
vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual<typeof import("react-router-dom")>("react-router-dom");
  return { ...actual, useNavigate: () => navigateMock };
});

describe("LoginPage", () => {
  it("submits once and shows error on invalid credentials", async () => {
    loginMock.mockRejectedValueOnce(new Error("Invalid email or password"));
    render(<MemoryRouter><LoginPage /></MemoryRouter>);
    const user = userEvent.setup();
    await user.clear(screen.getByLabelText(/email/i));
    await user.type(screen.getByLabelText(/email/i), "a@b.com");
    await user.clear(screen.getByLabelText(/password/i));
    await user.type(screen.getByLabelText(/password/i), "bad");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));
    await waitFor(() => expect(screen.getByText(/Invalid email or password/i)).toBeInTheDocument());
    expect(loginMock).toHaveBeenCalledTimes(1);
  });

  it("recovers after failed request then success", async () => {
    loginMock.mockRejectedValueOnce(new Error("Service unavailable"));
    loginMock.mockResolvedValueOnce(undefined);
    render(<MemoryRouter><LoginPage /></MemoryRouter>);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));
    await screen.findByText(/Service unavailable/i);
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));
    await waitFor(() => expect(loginMock).toHaveBeenCalledTimes(2));
  });
});
