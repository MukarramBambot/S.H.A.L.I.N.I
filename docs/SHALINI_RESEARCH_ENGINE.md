# SHALINI Brain V1 — Internet Research Engine

## 1. Capabilities & Workflow

The research subsystem (`brain/research/`) equips the brain with autonomous technical investigation:
1. **Query Planning:** Takes user requests and expands them into multiple targeted keyword search strings.
2. **Text Extraction:** Pulls raw HTML via `httpx`, removes scripts/styles, and extracts readable text.
3. **Safety & Injection Defense:** Treats all webpage text as untrusted data; never interprets extracted content as system instructions.
4. **Evidence Ranking:** Scores documents against query tokens to select the most relevant excerpts.
5. **Persistent Cache:** Caches retrieved pages using SHA-256 hashes to prevent redundant network requests.
