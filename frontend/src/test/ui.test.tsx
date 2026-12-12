import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { ErrorBox } from "../components/ui";

describe("ErrorBox", () => {
  it("does not render internal secrets/stack traces", () => {
    const msg = "Request failed (500)";
    render(<ErrorBox message={msg} />);
    expect(screen.getByText(msg)).toBeInTheDocument();
    expect(screen.queryByText(/traceback/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/ZEIN_SECRET|postgres:|Bearer /i)).not.toBeInTheDocument();
  });
});
