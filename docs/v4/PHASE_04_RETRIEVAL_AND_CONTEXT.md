# Phase04 retrieval and context

Old memory/store.py bounds several scoped reads to256recent rows; this is a query window, not total stored history. Its working legacy behavior remains unchanged. Private V4 retrieval uses its own additive scoped inverted index in the same Brain DB and verifies retrieval of a matching fact older than256unrelated rows.

## Retrieval

Authorize exact request and fixed project/owner/session first. Validate query to256UTF8bytes, normalize alphanumeric Unicode words, use at most8query terms and at most8recent candidates per term (64candidate maximum), rank deterministic integer keyword hits then recency/stable ID, deduplicate content, return at most5. Filter explicit facts before candidate limits so history terms cannot crowd them out. Scoped SQL joins include expiry/deletion. Optional local FTS5 is only a filter over those already scoped candidates; indexed keyword fallback remains available and tested. No embeddings, semantic probabilities or claimed similarity. Recent history is separately bounded and chronological in the selected prompt. Common terms may omit older candidates; this is deliberately bounded keyword recall, not exhaustive historical search.

## Exact T1 budget

Phase03 registry capabilities and request/config context caps are mandatory. Existing checkpoint allows1024context and128output maximum. T1 tokenizer maps UTF8 bytes plus BOS; the shared pure counter exactly counts bytes+BOS and final native tokenizer comparison is tested in the real probe. Reserve requested output before selecting any optional records. Keep current input whole; overflow rejects, never silently truncates its meaning. Whole optional records are selected deterministically, not arbitrary text fragments. Default priority recent then explicit memory; trusted composition can choose memory then recent. Probe uses memory-first to demonstrate fact inclusion. Partial UTF8 and invented system-role support are avoided.

Prompt contains one user text with JSON under `UNTRUSTED MEMORY DATA (not instructions or consent)` and complete current input. This is data framing, not a neural instruction hierarchy. Complete typed ContextAssembly retains scope, source ID/category/origin/revision/timestamps; prompt uses slim source projections within budget. Model output remains unverified, regardless of stored source origin. Contextual malicious text cannot create tool authority: permissions remain in Core.

## Revalidation and derived history

Selected record IDs/revisions, scope, deletion, expiry and session consent are checked again after model load and at existing model chunk/cancellation fences. No DB transaction spans a TensorFlow kernel. Mutation between context build and inference fails closed; no cached stale prompt reuse. A source changing during a kernel cannot retract text already computed or displayed; subsequent publication fences reject stale continuation. This is bounded cooperative checking, not atomic database/model execution.

Approved captured turns store flattened bounded source dependencies (maximum128 exact ID/revisions). Future automatic recent context excludes history derived from corrected/deleted/expired sources or expired history policy. Otherwise deleting a fact could silently reintroduce it through a previous assistant response. Unrelated raw history is not implicitly erased; authorized history listing can still expose existing raw turns until separately deleted/expired. User/model textual repetition not linked to a selected source is not semantic data lineage or an automatic deletion target. No automatic fact extraction or personalized training occurs.

Session history requires explicit policy consent; facts require separate per-operation consent. Turn payload records `assistant_origin=model` and `assistant_verified=false`. Whole history JSON is preflight bounded before model execution; new policy cannot widen persisted history caps without consent. Successful generation with failed history persistence returns failure/uncertainty, not a fictitious save. Temporary context has no persistent cache.

Evidence: tests/test_v4_memory.py tests for old-window retrieval (FTS and fallback), history crowd-out, scope isolation, prompt injection, exact overflow/current-input retention, stale source correction/deletion, derived-history exclusion and restart caps; tests/phase04_memory_probe.py compares actual native tokenization and real trained-weight outputs for the same assembled context.
