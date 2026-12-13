# 0001: Record architecture decisions as ADRs

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0

## Context
GroundCheck makes many technology choices (search method, verifier model, LLM provider, hosting). Months later, the code shows *what* was chosen but not *why*, nor what was rejected. An interviewer will ask "why not X?" for almost every choice.

## Decision
Every significant decision gets a short Markdown file in `docs/adr/`, numbered in order, using the template in `0000-template.md`: context, decision, alternatives with reasons for rejection, consequences, and an interview explanation. ADRs are never rewritten after acceptance; a changed decision gets a new ADR that supersedes the old one.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Decisions only in commit messages | Hard to find, no place for alternatives and trade-offs. |
| One long design document | Gets edited over time, so the history of *why* a decision changed is lost. |
| A wiki outside the repo | Drifts from the code; reviewers do not see it in the same pull request. |

## Consequences
A few minutes of writing per decision. In return the reasoning is versioned next to the code, and "proposed" ADRs make open questions visible.

## How I would explain this in an interview
I kept an ADR log: one small file per decision with the alternatives and why I rejected them. It forced me to justify each choice before building, and it is the first place I look when someone asks "why didn't you use X?".
