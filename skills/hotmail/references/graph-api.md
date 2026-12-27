# Microsoft Graph Mail API reference (`Mail.ReadWrite`, no send / no hard delete)

Notes on how `scripts/hotmail.py` queries and safely updates a personal
Hotmail / Outlook.com mailbox (`consumers` tenant).

## Endpoints used

Every Graph call goes to `https://graph.microsoft.com/v1.0`:

| CLI command | Method & endpoint | Notes |
|---|---|---|
| `status` / `login` | `GET /me?$select=displayName,mail,userPrincipalName,id` | Verifies active token, scopes, and account |
| `folders` | `GET /me/mailFolders` | Returns folder IDs, display names, unread & total counts |
| `list` | `GET /me/mailFolders/{folder}/messages` (or `/me/messages` for `--folder all`) | Uses `$orderby=receivedDateTime desc` and optional `$filter` |
| `search` | `GET /me/messages` (or folder variant) | Uses KQL `$search="..."` by default, or raw `$filter` via `--odata-filter` |
| `read` | `GET /me/messages/{id}` + `GET /me/messages/{id}/attachments` | Requests `Prefer: outlook.body-content-type="text"`; does not mark unread messages as read |
| `mark` | `PATCH /me/messages/{id}` with `{"isRead": true\|false}` | Updates read/unread state |
| `move` / `archive` | `POST /me/messages/{id}/move` with `{"destinationId": "<folder>"}` | Moves message; Graph returns a new `id` (`newId`) |
| `delete` | `POST /me/messages/{id}/move` with `{"destinationId": "deleteditems"}` | Soft-delete only (recoverable in Deleted Items for 30 days) |
| `draft create` | `POST /me/messages` | Saves a new draft in Drafts (`isDraft: true`); never sends |
| `draft reply` | `POST /me/messages/{id}/createReply` (or `createReplyAll`) + optional `PATCH /me/messages/{draftId}` for HTML | Saves a threaded reply draft in Drafts; never sends |

OAuth requests (`POST`) go exclusively to:
- `https://login.microsoftonline.com/consumers/oauth2/v2.0/devicecode`
- `https://login.microsoftonline.com/consumers/oauth2/v2.0/token`

## Hard-blocked operations (enforced in code)

`validate_safe_graph_request()` runs before every Graph API call and rejects:
- Any HTTP method other than `GET`, `POST`, `PATCH` (so `DELETE` is impossible).
- Any URL host other than `https://graph.microsoft.com`.
- Any path containing segments `/send`, `/sendMail`, `/permanentDelete`,
  `/reply`, `/replyAll`, or `/forward` (case-insensitive).

In addition, `Mail.Send` is excluded from `SCOPES`, and mutating commands
require `--yes` (refusing execution with exit code `2` and printing a preview
if omitted; `--dry-run` previews and exits `0`).

## `$search` vs `$filter` rules

Microsoft Graph enforces strict query-parameter rules on `/me/messages`:

1. **`$search` cannot be combined with `$filter` or `$orderby`.**
   Graph returns `400 Bad Request` if they appear together. Results from
   `$search` are ordered by relevance/recency by Microsoft.
2. **`$filter` + `$orderby` ordering rule (`InefficientFilter`).**
   When combining `$filter` and `$orderby=receivedDateTime desc`, Microsoft
   Graph requires `receivedDateTime` to appear **first** in `$filter`.
   `hotmail.py list --unread` automatically prepends
   `receivedDateTime ge 1970-01-01T00:00:00Z and isRead eq false` when
   `--since` is omitted so Graph accepts the query.

## Useful KQL patterns for `search`

```bash
# Free text + boolean operators
uv run scripts/hotmail.py search "invoice OR receipt" --json

# Sender + date window
uv run scripts/hotmail.py search --from stripe --since 2026-01-01 --until 2026-06-30 --json

# Subject + attachments only
uv run scripts/hotmail.py search --subject "Your receipt" --has-attachments --json

# Combine free text and KQL qualifiers directly
uv run scripts/hotmail.py search "from:anthropic.com OR from:openai.com billing" --json

# Raw OData $filter when exact field matching is needed
uv run scripts/hotmail.py search --odata-filter "isRead eq false and hasAttachments eq true" --json
```

## Well-known folder names

Pass any of these to `--folder` or `--to` (case-insensitive), `all` for
`list`/`search` across all folders, or a folder `id` returned by `folders`:

- `inbox` (default for `list`)
- `archive`
- `sentitems`
- `drafts`
- `deleteditems`
- `junkemail`

## Pagination, retries, and message IDs

- `list` and `search` follow `@odata.nextLink` automatically until `--limit`
  messages are collected, validating that every `nextLink` points to
  `https://graph.microsoft.com`.
- Transient `429`, `503`, and `504` responses are retried up to 3 times on
  idempotent `GET` requests (respecting `Retry-After`, capped at 30 seconds).
  Mutating `POST`/`PATCH` calls are never auto-retried on transient errors to
  avoid duplicate drafts or moves (only a `401` refreshes the access token once).
- Moving, archiving, or soft-deleting a message causes Microsoft Graph to assign
  a new message ID; `move`, `archive`, and `delete` report both `oldId` and
  `newId`.
