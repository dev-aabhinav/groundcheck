import { describe, expect, it } from "vitest";
import { segment } from "./segments";

describe("segment", () => {
  it("splits claims and the text between them, losing no characters", () => {
    const text = "Paris is big. [1] It has a tower.";
    const parts = segment(text, [
      { start: 0, end: 17 },
      { start: 18, end: 33 },
    ]);
    expect(parts.map((p) => p.text).join("")).toBe(text);
    expect(parts.map((p) => p.claim)).toEqual([0, null, 1]);
    expect(parts[2]?.start).toBe(18);
  });

  it("lets the earlier claim win when spans overlap", () => {
    const parts = segment("abcdef", [
      { start: 0, end: 4 },
      { start: 2, end: 6 },
    ]);
    expect(parts.map((p) => [p.text, p.claim])).toEqual([
      ["abcd", 0],
      ["ef", 1],
    ]);
  });

  it("clamps spans that run past the text", () => {
    const parts = segment("abc", [{ start: 1, end: 99 }]);
    expect(parts.map((p) => [p.text, p.claim])).toEqual([
      ["a", null],
      ["bc", 0],
    ]);
  });

  it("cuts at human-marked spans even inside a claim", () => {
    const parts = segment("abcdef", [{ start: 0, end: 6 }], [{ start: 2, end: 4 }]);
    expect(parts.map((p) => [p.text, p.claim, p.human])).toEqual([
      ["ab", 0, false],
      ["cd", 0, true],
      ["ef", 0, false],
    ]);
  });

  it("returns nothing for empty text", () => {
    expect(segment("", [{ start: 0, end: 3 }])).toEqual([]);
  });
});
