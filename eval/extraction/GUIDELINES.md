# Claim annotation guidelines

These rules were used to write `gold.jsonl`. They match the rules the LLM
extractor is given (`groundcheck/claims/llm_extractor.py`), on purpose: the
gold set measures how well an extractor follows *our* definition of a claim.
The rules were written, and the gold claims labelled, before any extractor was
run on these answers.

## Unit

Each answer is split into sentences by `groundcheck.claims.base.sentence_units`.
Gold claims are listed per sentence. A sentence with at least one gold claim
is *check-worthy*.

## What is a claim

A statement a source document could support or contradict: facts, numbers,
dates, names, descriptions of a place, product, person or event, steps of a
procedure, and attributed opinions ("Reviewers praised the tacos").

## Rules

1. **Atomic.** One fact per claim. Coordinated items joined by "and" or
   commas become separate claims ("serves salads and sandwiches" gives two).
   Exceptions, kept as one claim:
   - alternatives joined by "or" ("iPhone, iPad, or iPod touch");
   - one time range shared by several days ("4 PM to 10 PM on Thursdays
     and Fridays");
   - the ingredients combined in one recipe step;
   - a place shared by several found objects is repeated in each claim.
2. **Self-contained.** Pronouns and vague references are replaced with what
   they refer to, using only the answer ("It has a 4-star rating" becomes
   "Wingman Rodeo - Montecito Street has a 4-star rating").
3. **Faithful.** Keep the answer's wording and qualifiers (numbers, dates,
   "about", "according to reviews"). Never correct the answer, never add
   facts. Spelling errors in the answer are kept ("scrubbier pad").
4. **Skip** sentences with nothing checkable: greetings ("Sure!"), comments
   about the answer or its sources ("Based on the passages provided:",
   "Unable to answer based on given passages."), headings ("Passage 1:"),
   questions, and the writer's own unattributed opinions, advice or
   recommendations ("is a must-visit", "consult a professional").
   Inline source references such as "(Passage 1)" are dropped from claims.
5. **Procedures** are written as statements: "Sand the area" becomes
   "The entire area should be sanded".

## Known judgement calls

- General caveats such as "hotel prices can fluctuate depending on the time
  of year" were kept as claims (checkable in principle), while "these
  instructions may not suit all countertops" was skipped as advice.
- Summary sentences that restate earlier facts ("Overall, X is known for its
  affordable prices") were labelled again, because an extractor sees each
  sentence on its own.
- "Serve and enjoy!" has no checkable content and was skipped.
