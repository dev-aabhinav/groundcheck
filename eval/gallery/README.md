# Examples gallery inputs

`eval/build_gallery.py` runs the free default pipeline (rule-based claims, NLI xsmall) on these inputs and writes `web/src/data/examples.json`, which the web app's gallery shows. The reports are real pipeline output. Only the timing field is zeroed, so rebuilding on another machine gives the same file.

## Two kinds of example

**Real AI answers (RAGTruth, MIT licence).** The answers and their passages are taken from RAGTruth ([ParticleMedia/RAGTruth](https://github.com/ParticleMedia/RAGTruth) @ `c103204`). RAGTruth's QA passages come from MS MARCO, which has its own terms. The examples are picked by a fixed rule, not by how well GroundCheck does on them:
- start from our RAGTruth **dev** split, in manifest order;
- keep QA responses only;
- take the first two that human annotators marked as containing a hallucination, and the first two they did not.

The gallery shows the human-marked spans next to GroundCheck's verdicts, so disagreements stay visible.

**Constructed examples (`constructed.json`).** We wrote these short answers and source texts, each to show one problem: a satire source, wrong footnotes, a contradiction plus an uncited claim. Their URLs use the reserved `.example` domain (RFC 2606), so no real site or publication is imitated. They are illustrations, not evidence about accuracy.

## Things the gallery already shows (for M8)
- **Satire example:** the satire page contains the claim almost word for word, but with the whole page as evidence the verifier says "not enough info". Given only the matching sentence, it says "supported". The likely cause is that the page's "all stories are fictional" footer is in the same premise. This has not been analysed yet.
- **RAGTruth 12281:** the answer's sentences about the passages themselves ("Unable to answer based on given passages") are treated as factual claims and come out "contradicted". This is a claim-extraction weakness.
