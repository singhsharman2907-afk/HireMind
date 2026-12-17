import React from "react";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { ScoreRing } from "../components/ScoreRing";
import { StatusBadge } from "../components/StatusBadge";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import { LoginPage } from "../pages/LoginPage";

describe("HireMind UI Components", () => {
  it("renders ScoreRing with rounded percentage", () => {
    render(<ScoreRing score={86.7} label="Match" />);
    expect(screen.getByText("87%")).toBeInTheDocument();
    expect(screen.getByText("Match")).toBeInTheDocument();
  });

  it("renders StatusBadge with status text", () => {
    render(<StatusBadge status="shortlisted" />);
    expect(screen.getByText("shortlisted")).toBeInTheDocument();
  });

  it("renders LoginPage form controls", () => {
    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter>
            <LoginPage />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>
    );
    expect(screen.getByText(/Sign in to HireMind/i)).toBeInTheDocument();
    expect(screen.getByPlaceholderText("recruiter@company.com")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Sign In/i })).toBeInTheDocument();
  });
});
