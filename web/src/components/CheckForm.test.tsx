import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CheckForm, toRequestSource, validate } from "./CheckForm";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const text = (t: string) => ({ mode: "text" as const, text: t, url: "" });

describe("validate", () => {
  it("accepts a normal request", () => {
    expect(validate("An answer.", [text("A source.")])).toBeNull();
  });
  it("names the first problem in words", () => {
    expect(validate(" ", [text("x")])).toMatch(/Paste the answer/);
    expect(validate("a", [text("x"), text("")])).toBe("Source [2] is empty.");
    expect(validate("a", [{ mode: "url", text: "", url: "ftp://x" }])).toMatch(/http/);
    expect(validate("a".repeat(5001), [text("x")])).toMatch(/5,000/);
  });
  it("sends only the field that matches the source's mode", () => {
    expect(toRequestSource({ mode: "url", text: "ignored", url: " https://a.org " })).toEqual({
      url: "https://a.org",
    });
    expect(toRequestSource(text("body"))).toEqual({ text: "body" });
  });
});

describe("CheckForm", () => {
  it("explains a network failure and points to the examples", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    render(<CheckForm />);
    fireEvent.change(screen.getByLabelText("AI answer"), { target: { value: "Paris is in France." } });
    fireEvent.change(screen.getByLabelText("Source 1 text"), { target: { value: "Paris, France." } });
    fireEvent.click(screen.getByRole("button", { name: "Check answer" }));
    expect(await screen.findByText(/Could not reach the API/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "examples" })).toBeTruthy();
  });

  it("shows the server's busy message with its retry time", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "busy" }), { status: 503, headers: { "Retry-After": "7" } }),
      ),
    );
    render(<CheckForm />);
    fireEvent.change(screen.getByLabelText("AI answer"), { target: { value: "Paris is in France." } });
    fireEvent.change(screen.getByLabelText("Source 1 text"), { target: { value: "Paris, France." } });
    fireEvent.click(screen.getByRole("button", { name: "Check answer" }));
    expect(await screen.findByText(/Try again in 7 seconds/)).toBeTruthy();
  });

  it("without an API, says so up front and does not offer to submit", () => {
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    render(<CheckForm apiUrl={null} />);
    expect(screen.getByRole("note").textContent).toMatch(/not available on this site/);
    expect(screen.getByRole("link", { name: "examples" })).toBeTruthy();
    const button = screen.getByRole("button", { name: "Check answer" }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    expect(screen.queryByText(/^API:/)).toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });
});
