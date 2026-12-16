import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { findExample } from "@/lib/data";
import { ReportView } from "./ReportView";

afterEach(cleanup);

// A real report from the gallery (built by the Python pipeline), so this test
// also catches drift between the generated JSON and the components.
const example = findExample("wrong-citations");
if (!example) throw new Error("gallery example missing");

describe("ReportView", () => {
  it("highlights every claim and shows the first claim's evidence", () => {
    render(<ReportView answer={example.answer} report={example.report} />);
    const claims = screen.getAllByRole("button", { name: /^Claim \d/ });
    expect(claims).toHaveLength(example.report.claims.length);
    expect(claims[0]?.getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByText("Claim 1")).toBeTruthy();
  });

  it("selects a claim with the keyboard", () => {
    render(<ReportView answer={example.answer} report={example.report} />);
    const second = screen.getAllByRole("button", { name: /^Claim \d/ })[1];
    if (!second) throw new Error("expected two claims");
    fireEvent.keyDown(second, { key: "Enter" });
    expect(second.getAttribute("aria-pressed")).toBe("true");
    const evidence = document.getElementById("evidence");
    if (!evidence) throw new Error("no evidence panel");
    expect(within(evidence).getByText("Claim 2")).toBeTruthy();
    expect(within(evidence).getByText(/Wrong source/)).toBeTruthy();
  });

  it("always shows every disclaimer", () => {
    render(<ReportView answer={example.answer} report={example.report} />);
    for (const text of example.report.disclaimers) {
      expect(screen.getAllByText(text).length).toBeGreaterThan(0);
    }
  });

  it("names sources' claims by their on-page numbers, not internal ids", () => {
    render(<ReportView answer={example.answer} report={example.report} />);
    expect(screen.queryByText(/claims? c\d/)).toBeNull();
  });
});
