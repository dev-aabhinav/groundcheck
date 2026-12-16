// Split an answer into pieces for highlighting.
//
// Each claim has a span [start, end) into the original answer text. The page
// shows the answer with each claim's characters wrapped in a highlight, and
// plain text in between. Doing this as a pure function (no React) makes it
// easy to test the tricky cases: overlaps, gaps, spans past the end.

export interface Span {
  start: number;
  end: number;
}

export interface Segment {
  text: string;
  start: number;
  /** Index into the claims array, or null for text that is not part of a claim. */
  claim: number | null;
  /** True when a human annotator marked these characters (gallery only). */
  human: boolean;
}

/**
 * Pieces of `text` in order. Claims are assumed not to overlap (the extractor
 * produces sentence spans); if they ever do, the earlier claim wins so no
 * character is shown twice. Human-marked spans may cut across claims, so
 * boundaries are taken from both.
 */
export function segment(text: string, claims: Span[], human: Span[] = []): Segment[] {
  const clamp = (n: number) => Math.max(0, Math.min(text.length, n));
  const owner: (number | null)[] = new Array(text.length).fill(null);
  claims.forEach((span, index) => {
    for (let i = clamp(span.start); i < clamp(span.end); i++) {
      if (owner[i] === null) owner[i] = index;
    }
  });
  const marked: boolean[] = new Array(text.length).fill(false);
  for (const span of human) {
    for (let i = clamp(span.start); i < clamp(span.end); i++) marked[i] = true;
  }
  const out: Segment[] = [];
  for (let i = 0; i < text.length; i++) {
    const last = out[out.length - 1];
    if (last && last.claim === owner[i] && last.human === marked[i]) {
      last.text += text[i];
    } else {
      out.push({ text: text[i] ?? "", start: i, claim: owner[i] ?? null, human: marked[i] ?? false });
    }
  }
  return out;
}
