# Phase00.5 authorization design

Use the existing `tools.strict_write` implementation; do not create a competing permission service. Its typed WriteRequest, WriteContext, WritePreview, WriteRejected and private single-use approval already implement the needed action/scope/decision/error concepts. No additional ActionDescriptor/AuthorizationDecision hierarchy is needed for this bounded remediation.

## Enforcement

1. Registry registration has execution policy read_only, strict_write or isolated. Default is isolated. Unrecognized policies fail registration. Only write_text_file may declare strict_write.
2. Isolated registration replaces both the exported callable and registry entry with a function returning structured authorization_required. No __wrapped__ mutation callable is exported. A bare approved=True, UI confirmation or direct import cannot execute it. This contains unsupported browser, shell/app, power, memory-tool and filesystem mutations without inventing incomplete generic consent.
3. Legacy dispatch always refuses write_text_file/make_folder/delete_file, ignoring injected context/confirm kwargs. Agent returns structured denial for isolated tools before any old UI yes/no prompt. Strict-disabled writer requests likewise return authorization_required without prompting.
4. `files.write_text_file(path, content, *, context, confirm)` supports trusted Python integration. It requires actual WriteContext and callable consent, then executes the existing strict gate. The external schema exposes only path/content. JSON objects/booleans do not become authority. dispatch_strict_write rejects invalid context types too.
5. Existing strict opt-in Agent/Core behavior remains: a trusted configured project, fresh per-request context/Event and local consent callback. Production Core/strict defaults are unchanged. A caller unable to supply trusted scope/consent receives structured denial; there is no automatic fallback.

## Binding and lifecycle

WriteContext carries allowed root, request/task ID, caller, cancellation Event and optional live scope predicate. WriteRequest carries relative validated destination, exact UTF8 bytes and SHA256. Snapshot pins observed target/ancestor identity and previous version/content hash. Consent receives operation=create/overwrite, request ID, root, destination, content digest/size and previous digest, not the payload. Only literal True from the trusted callback grants approval; model text never supplies the callback.

The in-process approval is bound to that exact context object/request and observed snapshot, lock-protected, single-use, expires after60seconds, and is rechecked after prompting and before commit. Different path/content/project/request fails mismatch; scope changes/cancellation/expiry revoke it. Tokens are not serialized into model history. Native NTFS transaction timeout is bounded to five seconds and remaining approval lifetime. No automatic retry exists.

Paths must be safe relative local NTFS targets below the configured root; traversal, device/ADS/reserved/protected forms and oversize data are rejected. Ancestor handles, canonical same-volume identities, reparse/hardlink refusal and version comparison defend TOCTOU. Existing parents are required; no implicit directory creation. Transaction readback verifies bytes; uncommitted operations roll back and handles close in finally. There is no new portable or non-NTFS fallback, temp-file publication path or destructive migration.

## Structured outcomes

| Case | Outcome/category |
|---|---|
| Missing/forged context, disabled legacy write, unsupported mutation | authorization_required / authorization_required |
| Trusted consent false/non-True | rejected / approval_denied |
| Expired or reused approval | approval_expired / approval_used |
| Changed request/target/project | approval_mismatch; stale_target on changed filesystem identity |
| Malformed arguments | invalid_arguments |
| Traversal/device/ADS/reparse/hardlink/protected target | unsafe_target (shared redacted category) |
| Cancellation | cancelled / cancelled |
| Disk-full | rejected / disk_full |
| Access denied | rejected / access_denied |
| Interrupted write, possible side effect | unknown / commit_outcome_unknown |
| Other OS failure | rejected / filesystem_error |
| Unexpected non-OS exception | rejected / internal_error; no automatic retry |

`_filesystem_error` maps errno and Windows errors without returning paths or exception strings. Existing audit events remain bounded/redacted; telemetry callback failures still have the inherited diagnostic limitation V4-008. A caller must inspect uncertain outcomes, never replay automatically. The unchanged native adapter owns rollback; fault-injection tests do not prove actual disk-full or all OS crash behavior.

## Compatibility/security tradeoff

Read-only time/system/file/memory/browser-text functions retain results and require no prompt. All eighteen unsupported model tools retain names, schema and callable entry points but return authorization_required. This intentionally suspends their former side effects, including successful generic-confirmed actions, until an operation-specific scoped adapter exists. It is isolation, not full feature parity or generic authorization support. Browser-profile initialization and app-owned SQLite/cache/WAV persistence remain trusted service I/O, not arbitrary mutation tools. No production flag is flipped; no model selection changes.

Do not label legacy read APIs project-confined: their existing path visibility remains a separate risk. Do not expose SafeToolRunner/PatchEngine or UI callbacks to model text to restore isolated functionality. Trusted Python adapters are not a sandbox for hostile code in the process.
