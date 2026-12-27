# /// script
# requires-python = ">=3.14"
# dependencies = []
# ///
"""Hotmail / Outlook.com CLI via Microsoft Graph API (safe Mail.ReadWrite).

Uses OAuth 2.0 Device Code Flow against the Microsoft ``consumers`` tenant
with delegated scopes ``Mail.ReadWrite``, ``User.Read``, and ``offline_access``.

Hard safety guarantees enforced in code:
- ``Mail.Send`` is never requested and ``/send``, ``/sendMail``, ``/reply``,
  ``/replyAll``, and ``/forward`` endpoints are hard-blocked. Only drafts can
  be created so the user always reviews and sends manually.
- Hard deletion is forbidden: HTTP ``DELETE`` and ``/permanentDelete`` are
  hard-blocked. ``delete`` moves messages to ``deleteditems`` (recoverable).
- All mutating commands (``mark``, ``move``, ``archive``, ``delete``,
  ``draft``) support ``--dry-run`` preview and require ``--yes`` to execute.

Run directly with uv or Python 3.14+:

    uv run scripts/hotmail.py status
    uv run scripts/hotmail.py list --limit 10 --json
    uv run scripts/hotmail.py search "from:stripe invoice" --json
    uv run scripts/hotmail.py read <message-id> --json
    uv run scripts/hotmail.py archive <message-id> --dry-run
    uv run scripts/hotmail.py archive <message-id> --yes --json
"""

import argparse
import json
import os
import re
import ssl
import stat
import sys
import tempfile
import time
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Literal, Self
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

AUTH_BASE_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0"
GRAPH_BASE_URL = "https://graph.microsoft.com/v1.0"
GRAPH_HOST = "graph.microsoft.com"
SCOPES: tuple[str, ...] = ("Mail.ReadWrite", "User.Read", "offline_access")
DEVICE_CODE_GRANT_TYPE = "urn:ietf:params:oauth:grant-type:device_code"

ALLOWED_GRAPH_METHODS: frozenset[str] = frozenset({"GET", "POST", "PATCH"})
FORBIDDEN_GRAPH_SEGMENTS: frozenset[str] = frozenset(
    {
        "send",
        "sendmail",
        "permanentdelete",
        "reply",
        "replyall",
        "forward",
    }
)

HTTP_TIMEOUT_SECONDS = 30.0
TOKEN_REFRESH_MARGIN_SECONDS = 120
MAX_GET_RETRIES = 3
MAX_GRAPH_PAGE_SIZE = 100

CONFIG_DIR_ENV = "HOTMAIL_CONFIG_DIR"
CLIENT_ID_ENV = "HOTMAIL_CLIENT_ID"

WELL_KNOWN_FOLDERS: frozenset[str] = frozenset(
    {
        "archive",
        "clutter",
        "conflicts",
        "conversationhistory",
        "deleteditems",
        "drafts",
        "inbox",
        "junkemail",
        "localfailures",
        "msgfolderroot",
        "outbox",
        "recoverableitemsdeletions",
        "scheduled",
        "searchfolders",
        "sentitems",
        "serverfailures",
        "syncissues",
    }
)

LIST_SELECT_FIELDS = (
    "id,subject,from,receivedDateTime,isRead,hasAttachments,bodyPreview,conversationId"
)
PREVIEW_SELECT_FIELDS = "id,subject,from,receivedDateTime,isRead,parentFolderId"
READ_SELECT_FIELDS = (
    "id,subject,from,toRecipients,ccRecipients,receivedDateTime,"
    "isRead,hasAttachments,body,webLink,conversationId"
)
ATTACHMENT_SELECT_FIELDS = "id,name,contentType,size,isInline"

type GraphMethod = Literal["GET", "POST", "PATCH"]


# --- Errors -------------------------------------------------------------------


class HotmailError(Exception):
    """Base error for the Hotmail CLI."""


class ConfigError(HotmailError):
    """Missing or invalid local configuration."""


class AuthError(HotmailError):
    """Authentication or token refresh failed."""


class GraphApiError(HotmailError):
    """Microsoft Graph API returned an error or a forbidden call was blocked."""

    def __init__(self, status: int, code: str, message: str) -> None:
        self.status = status
        self.code = code
        super().__init__(f"Graph API error ({status} {code}): {message}")


# --- Data models --------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AppPaths:
    """Resolved paths for local config and OAuth tokens (always outside the repo)."""

    config_dir: Path
    config_file: Path
    token_file: Path


@dataclass(frozen=True, slots=True)
class TokenData:
    """Persisted OAuth 2.0 token bundle (secrets hidden from repr)."""

    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    expires_at: int
    scope: str
    token_type: str = "Bearer"

    def is_expired(self, *, now: float | None = None) -> bool:
        current = time.time() if now is None else now
        return current >= (self.expires_at - TOKEN_REFRESH_MARGIN_SECONDS)

    def has_write_scope(self) -> bool:
        granted = {s.lower() for s in self.scope.split()}
        return "mail.readwrite" in granted

    def to_dict(self) -> dict[str, Any]:
        return {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "expires_at": self.expires_at,
            "scope": self.scope,
            "token_type": self.token_type,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> Self:
        access_token = raw.get("access_token")
        refresh_token = raw.get("refresh_token")
        expires_at = raw.get("expires_at")
        if (
            not isinstance(access_token, str)
            or not access_token
            or not isinstance(refresh_token, str)
            or not refresh_token
            or not isinstance(expires_at, (int, float))
        ):
            raise AuthError("Stored token file is malformed; run `login` again.")
        return cls(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=int(expires_at),
            scope=str(raw.get("scope", " ".join(SCOPES))),
            token_type=str(raw.get("token_type", "Bearer")),
        )


@dataclass(frozen=True, slots=True)
class EmailAddress:
    """Normalized sender or recipient address."""

    name: str
    address: str

    def format_display(self) -> str:
        if self.name and self.name.lower() != self.address.lower():
            return f"{self.name} <{self.address}>"
        return self.address or self.name

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "address": self.address}


@dataclass(frozen=True, slots=True)
class MessagePreview:
    """Compact target metadata fetched before mutating operations."""

    id: str
    received_at: str
    sender: EmailAddress
    subject: str
    is_read: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "receivedDateTime": self.received_at,
            "from": self.sender.to_dict(),
            "subject": self.subject,
            "isRead": self.is_read,
        }


@dataclass(frozen=True, slots=True)
class MessageSummary:
    """Compact message representation for list and search results."""

    id: str
    received_at: str
    sender: EmailAddress
    subject: str
    is_read: bool
    has_attachments: bool
    preview: str
    conversation_id: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "receivedDateTime": self.received_at,
            "from": self.sender.to_dict(),
            "subject": self.subject,
            "isRead": self.is_read,
            "hasAttachments": self.has_attachments,
            "bodyPreview": self.preview,
            "conversationId": self.conversation_id,
        }


@dataclass(frozen=True, slots=True)
class AttachmentInfo:
    """Read-only metadata for a message attachment."""

    id: str
    name: str
    content_type: str
    size: int
    is_inline: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "contentType": self.content_type,
            "size": self.size,
            "isInline": self.is_inline,
        }


@dataclass(frozen=True, slots=True)
class MessageDetail:
    """Full message representation for `read`."""

    id: str
    received_at: str
    sender: EmailAddress
    to: tuple[EmailAddress, ...]
    cc: tuple[EmailAddress, ...]
    subject: str
    is_read: bool
    has_attachments: bool
    body_content_type: str
    body: str
    attachments: tuple[AttachmentInfo, ...]
    web_link: str
    conversation_id: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "receivedDateTime": self.received_at,
            "from": self.sender.to_dict(),
            "to": [r.to_dict() for r in self.to],
            "cc": [r.to_dict() for r in self.cc],
            "subject": self.subject,
            "isRead": self.is_read,
            "hasAttachments": self.has_attachments,
            "bodyContentType": self.body_content_type,
            "body": self.body,
            "attachments": [a.to_dict() for a in self.attachments],
            "webLink": self.web_link,
            "conversationId": self.conversation_id,
        }


@dataclass(frozen=True, slots=True)
class MailFolder:
    """Summary of a mail folder."""

    id: str
    display_name: str
    unread_count: int
    total_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "displayName": self.display_name,
            "unreadItemCount": self.unread_count,
            "totalItemCount": self.total_count,
        }


@dataclass(frozen=True, slots=True)
class DraftSummary:
    """Metadata for a created draft (never sent)."""

    id: str
    subject: str
    to: tuple[EmailAddress, ...]
    cc: tuple[EmailAddress, ...]
    bcc: tuple[EmailAddress, ...]
    body_content_type: str
    web_link: str
    conversation_id: str
    is_draft: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "subject": self.subject,
            "to": [r.to_dict() for r in self.to],
            "cc": [r.to_dict() for r in self.cc],
            "bcc": [r.to_dict() for r in self.bcc],
            "bodyContentType": self.body_content_type,
            "webLink": self.web_link,
            "conversationId": self.conversation_id,
            "isDraft": self.is_draft,
            "sent": False,
        }


# --- Local config & token storage ---------------------------------------------


def resolve_paths() -> AppPaths:
    """Resolve config and token paths under `~/.config/hotmail-skill`."""
    override = os.environ.get(CONFIG_DIR_ENV)
    if override:
        config_dir = Path(override).expanduser()
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME")
        base = Path(xdg).expanduser() if xdg else Path.home() / ".config"
        config_dir = base / "hotmail-skill"
    return AppPaths(
        config_dir=config_dir,
        config_file=config_dir / "config.toml",
        token_file=config_dir / "tokens.json",
    )


def _ensure_private_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    try:
        path.chmod(0o700)
    except OSError:
        pass


def _write_private_file(path: Path, content: str) -> None:
    """Atomically write a `0600` file in the target directory."""
    _ensure_private_dir(path.parent)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        tmp_path.replace(path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def load_config(paths: AppPaths) -> dict[str, Any]:
    """Load non-secret config from `config.toml` if it exists."""
    if not paths.config_file.exists():
        return {}
    try:
        with paths.config_file.open("rb") as handle:
            data = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"Failed to read {paths.config_file}: {exc}") from exc
    return dict(data)


def save_client_id(paths: AppPaths, client_id: str) -> None:
    """Persist `client_id` to `config.toml` without touching tokens."""
    cleaned = _validate_client_id(client_id)
    body = f'client_id = "{cleaned}"\n'
    _write_private_file(paths.config_file, body)


def _validate_client_id(raw: str) -> str:
    cleaned = raw.strip()
    if not re.fullmatch(r"[0-9a-fA-F-]{8,64}", cleaned):
        raise ConfigError(
            "Invalid Azure client_id format. Expected a UUID from your Azure App Registration."
        )
    return cleaned


def resolve_client_id(paths: AppPaths, cli_client_id: str | None = None) -> str:
    """Resolve Azure Application (client) ID from CLI flag, env var, or config.toml."""
    if cli_client_id:
        return _validate_client_id(cli_client_id)
    env_value = os.environ.get(CLIENT_ID_ENV)
    if env_value:
        return _validate_client_id(env_value)
    cfg = load_config(paths)
    cfg_value = cfg.get("client_id")
    if isinstance(cfg_value, str) and cfg_value.strip():
        return _validate_client_id(cfg_value)
    raise ConfigError(
        f"No Azure client_id configured. Set {CLIENT_ID_ENV} or pass "
        f"`--client-id <uuid>` to `login` (stored in {paths.config_file}). "
        "See references/azure-setup.md for App Registration setup steps."
    )


def load_tokens(paths: AppPaths) -> TokenData | None:
    """Load persisted OAuth tokens, warning if file permissions are too open."""
    if not paths.token_file.exists():
        return None
    try:
        mode = stat.S_IMODE(paths.token_file.stat().st_mode)
        if mode & 0o077:
            print(
                f"Warning: {paths.token_file} has permissions {oct(mode)}; expected 0o600.",
                file=sys.stderr,
            )
        raw = json.loads(paths.token_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AuthError(f"Failed to read token file {paths.token_file}: {exc}") from exc
    if not isinstance(raw, dict):
        raise AuthError("Token file must contain a JSON object; run `login` again.")
    return TokenData.from_dict(raw)


def save_tokens(paths: AppPaths, tokens: TokenData) -> None:
    """Atomically store OAuth tokens with `0600` permissions."""
    payload = json.dumps(tokens.to_dict(), indent=2) + "\n"
    _write_private_file(paths.token_file, payload)


def clear_tokens(paths: AppPaths, *, remove_config: bool = False) -> bool:
    """Delete local token file (and optionally config.toml). Returns True if anything was removed."""
    removed = False
    if paths.token_file.exists():
        paths.token_file.unlink()
        removed = True
    if remove_config and paths.config_file.exists():
        paths.config_file.unlink()
        removed = True
    return removed


# --- HTTP & OAuth 2.0 Device Code Flow ---------------------------------------


def _ssl_context() -> ssl.SSLContext:
    return ssl.create_default_context()


def _parse_json_bytes(raw: bytes) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HotmailError(f"Unexpected non-JSON response: {exc}") from exc
    if not isinstance(parsed, dict):
        raise HotmailError("Expected a JSON object response.")
    return parsed


def _oauth_post(endpoint: str, form: Mapping[str, str]) -> tuple[int, dict[str, Any]]:
    """POST form-encoded data exclusively to Microsoft's consumer OAuth endpoint."""
    url = f"{AUTH_BASE_URL}/{endpoint.lstrip('/')}"
    data = urlencode(form).encode("utf-8")
    req = Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(req, timeout=HTTP_TIMEOUT_SECONDS, context=_ssl_context()) as resp:
            return resp.status, _parse_json_bytes(resp.read())
    except HTTPError as exc:
        body = _parse_json_bytes(exc.read()) if exc.fp is not None else {}
        return exc.code, body
    except URLError as exc:
        raise AuthError(
            f"Network error contacting Microsoft OAuth: {exc.reason}"
        ) from exc


def _token_from_oauth_response(
    payload: Mapping[str, Any], *, fallback_refresh_token: str | None = None
) -> TokenData:
    access_token = payload.get("access_token")
    refresh_token = payload.get("refresh_token") or fallback_refresh_token
    expires_in = payload.get("expires_in", 3600)
    if not isinstance(access_token, str) or not access_token:
        raise AuthError("OAuth response did not include an access_token.")
    if not isinstance(refresh_token, str) or not refresh_token:
        raise AuthError(
            "OAuth response did not include a refresh_token. "
            "Ensure the `offline_access` scope is granted."
        )
    expires_at = int(time.time()) + int(expires_in)
    return TokenData(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_at=expires_at,
        scope=str(payload.get("scope", " ".join(SCOPES))),
        token_type=str(payload.get("token_type", "Bearer")),
    )


def device_code_login(client_id: str) -> TokenData:
    """Run OAuth 2.0 Device Code Flow against the personal-account `consumers` tenant."""
    status, start_payload = _oauth_post(
        "devicecode",
        {
            "client_id": client_id,
            "scope": " ".join(SCOPES),
        },
    )
    if status != 200:
        err = start_payload.get("error", f"http_{status}")
        desc = start_payload.get("error_description", "Device code request failed.")
        raise AuthError(f"Device code request failed ({err}): {desc}")

    device_code = str(start_payload["device_code"])
    user_code = str(start_payload["user_code"])
    verification_uri = str(
        start_payload.get("verification_uri")
        or start_payload.get("verification_url")
        or "https://microsoft.com/devicelogin"
    )
    expires_in = int(start_payload.get("expires_in", 900))
    interval = max(1, int(start_payload.get("interval", 5)))
    message = start_payload.get("message")

    if isinstance(message, str) and message.strip():
        print(message.strip(), file=sys.stderr, flush=True)
    else:
        print(
            f"Open {verification_uri} and enter code: {user_code}",
            file=sys.stderr,
            flush=True,
        )

    deadline = time.monotonic() + expires_in
    while time.monotonic() < deadline:
        time.sleep(interval)
        token_status, payload = _oauth_post(
            "token",
            {
                "grant_type": DEVICE_CODE_GRANT_TYPE,
                "client_id": client_id,
                "device_code": device_code,
            },
        )
        if token_status == 200:
            return _token_from_oauth_response(payload)

        error_code = str(payload.get("error", ""))
        if error_code == "authorization_pending":
            continue
        if error_code == "slow_down":
            interval += 5
            continue
        if error_code == "authorization_declined":
            raise AuthError("Sign-in was declined by the user.")
        if error_code == "expired_token":
            raise AuthError(
                "Device code expired before sign-in completed; run `login` again."
            )
        desc = str(payload.get("error_description", "Token polling failed."))
        raise AuthError(f"Sign-in failed ({error_code or token_status}): {desc}")

    raise AuthError("Timed out waiting for device-code sign-in; run `login` again.")


def refresh_access_token(client_id: str, current: TokenData) -> TokenData:
    """Exchange a refresh token for a fresh access token."""
    status, payload = _oauth_post(
        "token",
        {
            "grant_type": "refresh_token",
            "client_id": client_id,
            "refresh_token": current.refresh_token,
            "scope": " ".join(SCOPES),
        },
    )
    if status != 200:
        err = payload.get("error", f"http_{status}")
        desc = payload.get("error_description", "Token refresh failed.")
        raise AuthError(
            f"Token refresh failed ({err}): {desc}. Run `login` to re-authenticate."
        )
    return _token_from_oauth_response(
        payload, fallback_refresh_token=current.refresh_token
    )


# --- Safe Microsoft Graph Client (no send, no hard delete) --------------------


def validate_safe_graph_request(method: str, url: str) -> str:
    """Enforce host, HTTP method, and endpoint guardrails before every Graph call.

    Blocks:
    - Any host other than ``https://graph.microsoft.com``
    - Any HTTP method other than ``GET``, ``POST``, ``PATCH`` (forbids ``DELETE``)
    - Sending and permanent-deletion endpoints (``/send``, ``/sendMail``,
      ``/permanentDelete``, ``/reply``, ``/replyAll``, ``/forward``)
    """
    upper_method = method.upper()
    if upper_method not in ALLOWED_GRAPH_METHODS:
        raise GraphApiError(
            0,
            "ForbiddenMethod",
            f"HTTP method {upper_method!r} is forbidden (hard deletes are disabled).",
        )
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != GRAPH_HOST:
        raise GraphApiError(
            0,
            "InvalidHost",
            f"Refusing to send Graph credentials to unexpected URL host: {parsed.hostname!r}",
        )
    segments = [seg.lower() for seg in parsed.path.split("/") if seg]
    for seg in segments:
        if seg in FORBIDDEN_GRAPH_SEGMENTS:
            raise GraphApiError(
                0,
                "ForbiddenEndpoint",
                f"Endpoint segment {seg!r} is forbidden (sending and permanent delete are disabled).",
            )
    return url


class SafeGraphClient:
    """Microsoft Graph mail client enforcing no-send and soft-delete-only policies."""

    def __init__(self, paths: AppPaths, client_id: str, tokens: TokenData) -> None:
        self._paths = paths
        self._client_id = client_id
        self._tokens = tokens

    @property
    def tokens(self) -> TokenData:
        return self._tokens

    def _ensure_fresh_token(self) -> str:
        if self._tokens.is_expired():
            self._refresh_and_save()
        return self._tokens.access_token

    def _refresh_and_save(self) -> None:
        self._tokens = refresh_access_token(self._client_id, self._tokens)
        save_tokens(self._paths, self._tokens)

    def _build_url(
        self, path_or_url: str, params: Mapping[str, str] | None = None
    ) -> str:
        if path_or_url.startswith("https://"):
            return path_or_url
        base = f"{GRAPH_BASE_URL}/{path_or_url.lstrip('/')}"
        return f"{base}?{urlencode(params)}" if params else base

    def request(
        self,
        method: GraphMethod,
        path_or_url: str,
        *,
        params: Mapping[str, str] | None = None,
        json_body: Mapping[str, Any] | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        """Issue an authenticated Graph request with safety validation and token refresh."""
        url = validate_safe_graph_request(method, self._build_url(path_or_url, params))
        payload_bytes = (
            json.dumps(json_body).encode("utf-8") if json_body is not None else None
        )
        max_attempts = (MAX_GET_RETRIES + 1) if method == "GET" else 1

        refreshed_after_401 = False
        attempt = 0
        while True:
            access_token = self._ensure_fresh_token()
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
            }
            if payload_bytes is not None:
                headers["Content-Type"] = "application/json"
            if extra_headers:
                headers.update(extra_headers)
            req = Request(url, data=payload_bytes, headers=headers, method=method)
            try:
                with urlopen(
                    req, timeout=HTTP_TIMEOUT_SECONDS, context=_ssl_context()
                ) as resp:
                    return _parse_json_bytes(resp.read())
            except HTTPError as exc:
                status = exc.code
                raw_body = exc.read() if exc.fp is not None else b""
                if status == 401 and not refreshed_after_401:
                    self._refresh_and_save()
                    refreshed_after_401 = True
                    continue
                if status in (429, 503, 504) and attempt + 1 < max_attempts:
                    retry_after = _parse_retry_after(exc.headers.get("Retry-After"))
                    delay = (
                        retry_after if retry_after is not None else min(2**attempt, 8)
                    )
                    time.sleep(delay)
                    attempt += 1
                    continue
                code, message = _extract_graph_error(raw_body, status)
                raise GraphApiError(status, code, message) from exc
            except URLError as exc:
                if attempt + 1 < max_attempts:
                    time.sleep(min(2**attempt, 8))
                    attempt += 1
                    continue
                raise GraphApiError(0, "NetworkError", str(exc.reason)) from exc

    def get(
        self,
        path_or_url: str,
        *,
        params: Mapping[str, str] | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        return self.request(
            "GET", path_or_url, params=params, extra_headers=extra_headers
        )

    def post(
        self,
        path_or_url: str,
        *,
        json_body: Mapping[str, Any],
    ) -> dict[str, Any]:
        return self.request("POST", path_or_url, json_body=json_body)

    def patch(
        self,
        path_or_url: str,
        *,
        json_body: Mapping[str, Any],
    ) -> dict[str, Any]:
        return self.request("PATCH", path_or_url, json_body=json_body)

    # --- Read operations ------------------------------------------------------

    def get_profile(self) -> dict[str, Any]:
        return self.get(
            "me", params={"$select": "displayName,mail,userPrincipalName,id"}
        )

    def get_message_preview(self, message_id: str) -> MessagePreview:
        encoded_id = quote(message_id, safe="")
        raw = self.get(
            f"me/messages/{encoded_id}",
            params={"$select": PREVIEW_SELECT_FIELDS},
        )
        return MessagePreview(
            id=str(raw.get("id", message_id)),
            received_at=str(raw.get("receivedDateTime", "")),
            sender=_parse_recipient(raw.get("from")),
            subject=str(raw.get("subject", "")),
            is_read=bool(raw.get("isRead", False)),
        )

    def list_folders(self, *, limit: int = 50) -> list[MailFolder]:
        data = self.get(
            "me/mailFolders",
            params={
                "$top": str(max(1, min(limit, MAX_GRAPH_PAGE_SIZE))),
                "$select": "id,displayName,unreadItemCount,totalItemCount",
            },
        )
        items = data.get("value", [])
        return [
            MailFolder(
                id=str(item.get("id", "")),
                display_name=str(item.get("displayName", "")),
                unread_count=int(item.get("unreadItemCount", 0)),
                total_count=int(item.get("totalItemCount", 0)),
            )
            for item in items
            if isinstance(item, dict)
        ]

    def list_messages(
        self,
        *,
        folder: str = "inbox",
        limit: int = 20,
        unread: bool = False,
        since: str | None = None,
        until: str | None = None,
    ) -> list[MessageSummary]:
        endpoint = _messages_endpoint(folder)
        page_size = min(max(1, limit), MAX_GRAPH_PAGE_SIZE)
        params: dict[str, str] = {
            "$top": str(page_size),
            "$select": LIST_SELECT_FIELDS,
            "$orderby": "receivedDateTime desc",
        }
        odata_filter = build_odata_filter(unread=unread, since=since, until=until)
        if odata_filter:
            params["$filter"] = odata_filter
        return self._collect_message_summaries(endpoint, params=params, limit=limit)

    def search_messages(
        self,
        *,
        query: str | None = None,
        sender: str | None = None,
        subject: str | None = None,
        since: str | None = None,
        until: str | None = None,
        has_attachments: bool = False,
        odata_filter: str | None = None,
        folder: str = "all",
        limit: int = 20,
    ) -> list[MessageSummary]:
        endpoint = _messages_endpoint(folder)
        page_size = min(max(1, limit), MAX_GRAPH_PAGE_SIZE)
        params: dict[str, str] = {
            "$top": str(page_size),
            "$select": LIST_SELECT_FIELDS,
        }

        if odata_filter:
            if any((query, sender, subject, since, until, has_attachments)):
                raise HotmailError(
                    "Do not combine `--odata-filter` with KQL search terms or structured search flags."
                )
            params["$filter"] = odata_filter
            return self._collect_message_summaries(endpoint, params=params, limit=limit)

        kql = build_kql_query(
            query=query,
            sender=sender,
            subject=subject,
            since=since,
            until=until,
            has_attachments=has_attachments,
        )
        if not kql:
            raise HotmailError(
                "Provide a search query or at least one filter (--from, --subject, --since, --until, --has-attachments, --odata-filter)."
            )
        # Microsoft Graph forbids combining $search with $filter or $orderby.
        params["$search"] = f'"{kql}"'
        return self._collect_message_summaries(endpoint, params=params, limit=limit)

    def read_message(
        self,
        message_id: str,
        *,
        prefer_html: bool = False,
        max_chars: int | None = None,
    ) -> MessageDetail:
        encoded_id = quote(message_id, safe="")
        headers = {} if prefer_html else {"Prefer": 'outlook.body-content-type="text"'}
        raw = self.get(
            f"me/messages/{encoded_id}",
            params={"$select": READ_SELECT_FIELDS},
            extra_headers=headers,
        )

        raw_body_obj = raw.get("body")
        body_obj: Mapping[str, Any] = (
            raw_body_obj if isinstance(raw_body_obj, Mapping) else {}
        )
        body_type = str(body_obj.get("contentType", "text")).lower()
        body_content = str(body_obj.get("content", ""))
        if not prefer_html and body_type == "html":
            body_content = html_to_text(body_content)
            body_type = "text"
        else:
            body_content = body_content.replace("\r\n", "\n").strip()

        if max_chars is not None and max_chars > 0 and len(body_content) > max_chars:
            body_content = body_content[:max_chars].rstrip() + "\n... [truncated]"

        has_attachments = bool(raw.get("hasAttachments", False))
        attachments: tuple[AttachmentInfo, ...] = ()
        if has_attachments:
            att_data = self.get(
                f"me/messages/{encoded_id}/attachments",
                params={"$select": ATTACHMENT_SELECT_FIELDS, "$top": "100"},
            )
            attachments = tuple(
                AttachmentInfo(
                    id=str(a.get("id", "")),
                    name=str(a.get("name", "")),
                    content_type=str(a.get("contentType", "")),
                    size=int(a.get("size", 0)),
                    is_inline=bool(a.get("isInline", False)),
                )
                for a in att_data.get("value", [])
                if isinstance(a, dict)
            )

        return MessageDetail(
            id=str(raw.get("id", message_id)),
            received_at=str(raw.get("receivedDateTime", "")),
            sender=_parse_recipient(raw.get("from")),
            to=_parse_recipients(raw.get("toRecipients")),
            cc=_parse_recipients(raw.get("ccRecipients")),
            subject=str(raw.get("subject", "")),
            is_read=bool(raw.get("isRead", False)),
            has_attachments=has_attachments,
            body_content_type=body_type,
            body=body_content,
            attachments=attachments,
            web_link=str(raw.get("webLink", "")),
            conversation_id=str(raw.get("conversationId", "")),
        )

    # --- Safe write & organize operations (no send, no hard delete) -----------

    def mark_message(self, message_id: str, *, is_read: bool) -> dict[str, Any]:
        encoded_id = quote(message_id, safe="")
        updated = self.patch(
            f"me/messages/{encoded_id}",
            json_body={"isRead": is_read},
        )
        return {
            "id": str(updated.get("id", message_id)),
            "isRead": bool(updated.get("isRead", is_read)),
            "subject": str(updated.get("subject", "")),
        }

    def move_message(self, message_id: str, *, destination: str) -> dict[str, Any]:
        dest = _normalize_destination_folder(destination)
        encoded_id = quote(message_id, safe="")
        moved = self.post(
            f"me/messages/{encoded_id}/move",
            json_body={"destinationId": dest},
        )
        return {
            "oldId": message_id,
            "newId": str(moved.get("id", message_id)),
            "destination": dest,
            "subject": str(moved.get("subject", "")),
        }

    def soft_delete_message(self, message_id: str) -> dict[str, Any]:
        """Soft-delete a message by moving it to `deleteditems` (never hard-deletes)."""
        result = self.move_message(message_id, destination="deleteditems")
        result["softDeleted"] = True
        return result

    def create_draft(
        self,
        *,
        to: Sequence[str],
        subject: str,
        body: str,
        cc: Sequence[str] = (),
        bcc: Sequence[str] = (),
        is_html: bool = False,
    ) -> DraftSummary:
        """Create a draft in Drafts without sending it (`POST /me/messages`)."""
        payload: dict[str, Any] = {
            "subject": subject,
            "body": {
                "contentType": "HTML" if is_html else "Text",
                "content": body,
            },
            "toRecipients": _to_graph_recipients(to),
        }
        if cc:
            payload["ccRecipients"] = _to_graph_recipients(cc)
        if bcc:
            payload["bccRecipients"] = _to_graph_recipients(bcc)

        raw = self.post("me/messages", json_body=payload)
        return _parse_draft_summary(
            raw, fallback_content_type="html" if is_html else "text"
        )

    def create_reply_draft(
        self,
        message_id: str,
        *,
        body: str,
        reply_all: bool = False,
        is_html: bool = False,
    ) -> DraftSummary:
        """Create a reply draft linked to an existing thread (never sends it)."""
        encoded_id = quote(message_id, safe="")
        action = "createReplyAll" if reply_all else "createReply"

        if not is_html:
            raw = self.post(
                f"me/messages/{encoded_id}/{action}",
                json_body={"comment": body},
            )
            return _parse_draft_summary(raw, fallback_content_type="text")

        # For HTML replies, create the draft first to preserve the quoted thread,
        # then PATCH the draft's HTML body with the reply prepended.
        created = self.post(f"me/messages/{encoded_id}/{action}", json_body={})
        draft_id = str(created.get("id", ""))
        if not draft_id:
            raise GraphApiError(
                0, "MissingDraftId", "Graph did not return a draft ID from createReply."
            )
        existing_body_obj = created.get("body")
        existing_html = (
            str(existing_body_obj.get("content", ""))
            if isinstance(existing_body_obj, Mapping)
            else ""
        )
        merged_html = f"{body}\n{existing_html}" if existing_html else body
        patched = self.patch(
            f"me/messages/{quote(draft_id, safe='')}",
            json_body={"body": {"contentType": "HTML", "content": merged_html}},
        )
        return _parse_draft_summary(patched, fallback_content_type="html")

    def _collect_message_summaries(
        self,
        endpoint: str,
        *,
        params: Mapping[str, str],
        limit: int,
    ) -> list[MessageSummary]:
        results: list[MessageSummary] = []
        next_url: str | None = None
        first_page = True
        while len(results) < limit:
            data = (
                self.get(endpoint, params=params)
                if first_page
                else self.get(next_url or endpoint)
            )
            first_page = False
            values = data.get("value", [])
            if not isinstance(values, list):
                break
            for item in values:
                if not isinstance(item, dict):
                    continue
                results.append(_parse_message_summary(item))
                if len(results) >= limit:
                    break
            raw_next = data.get("@odata.nextLink")
            if not isinstance(raw_next, str) or not raw_next or not values:
                break
            next_url = raw_next
        return results


# --- Query builders & parsers -------------------------------------------------


def _normalize_destination_folder(folder: str) -> str:
    cleaned = folder.strip()
    if not cleaned:
        raise HotmailError("Destination folder cannot be empty.")
    lowered = cleaned.lower()
    return lowered if lowered in WELL_KNOWN_FOLDERS else cleaned


def _messages_endpoint(folder: str) -> str:
    cleaned = folder.strip()
    if not cleaned or cleaned.lower() == "all":
        return "me/messages"
    lowered = cleaned.lower()
    folder_segment = (
        lowered if lowered in WELL_KNOWN_FOLDERS else quote(cleaned, safe="")
    )
    return f"me/mailFolders/{folder_segment}/messages"


def _validate_iso_date(value: str, flag_name: str) -> str:
    """Validate YYYY-MM-DD."""
    trimmed = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", trimmed):
        try:
            datetime.strptime(trimmed, "%Y-%m-%d")
        except ValueError as exc:
            raise HotmailError(f"Invalid date for {flag_name}: {value!r}") from exc
        return trimmed
    raise HotmailError(f"Expected YYYY-MM-DD for {flag_name}, got {value!r}.")


def build_odata_filter(
    *,
    unread: bool = False,
    since: str | None = None,
    until: str | None = None,
) -> str | None:
    """Build an OData `$filter` compatible with `$orderby=receivedDateTime desc`.

    Microsoft Graph requires any `$orderby` property to appear first in `$filter`,
    so `receivedDateTime ge 1970-01-01T00:00:00Z` is prepended when filtering by
    `isRead` without an explicit `--since` bound (avoiding `InefficientFilter`).
    """
    clauses: list[str] = []
    if since:
        since_date = _validate_iso_date(since, "--since")
        clauses.append(f"receivedDateTime ge {since_date}T00:00:00Z")
    if until:
        until_date = _validate_iso_date(until, "--until")
        clauses.append(f"receivedDateTime le {until_date}T23:59:59Z")
    if unread:
        if not clauses:
            clauses.append("receivedDateTime ge 1970-01-01T00:00:00Z")
        clauses.append("isRead eq false")
    return " and ".join(clauses) if clauses else None


def _escape_kql_term(value: str) -> str:
    """Escape characters that break the outer Graph `$search="..."` wrapper."""
    return value.strip().replace("\\", "\\\\").replace('"', '\\"')


def _format_kql_field(field_name: str, value: str) -> str:
    escaped = _escape_kql_term(value)
    if any(ch.isspace() for ch in escaped):
        return f"{field_name}:({escaped})"
    return f"{field_name}:{escaped}"


def build_kql_query(
    *,
    query: str | None = None,
    sender: str | None = None,
    subject: str | None = None,
    since: str | None = None,
    until: str | None = None,
    has_attachments: bool = False,
) -> str:
    """Compose a KQL query string for Microsoft Graph `$search`."""
    parts: list[str] = []
    if query and query.strip():
        parts.append(_escape_kql_term(query))
    if sender and sender.strip():
        parts.append(_format_kql_field("from", sender))
    if subject and subject.strip():
        parts.append(_format_kql_field("subject", subject))
    if since:
        since_date = _validate_iso_date(since, "--since")
        parts.append(f"received>={since_date}")
    if until:
        until_date = _validate_iso_date(until, "--until")
        parts.append(f"received<={until_date}")
    if has_attachments:
        parts.append("hasAttachments:true")
    return " ".join(parts)


def parse_address_list(values: Sequence[str] | None) -> list[str]:
    """Parse repeated or comma-separated recipient email arguments."""
    if not values:
        return []
    addresses: list[str] = []
    for raw in values:
        for part in raw.split(","):
            cleaned = part.strip()
            if not cleaned:
                continue
            if "@" not in cleaned or any(ch.isspace() for ch in cleaned):
                raise HotmailError(f"Invalid email address: {cleaned!r}")
            addresses.append(cleaned)
    return addresses


def _to_graph_recipients(addresses: Sequence[str]) -> list[dict[str, dict[str, str]]]:
    return [{"emailAddress": {"address": addr}} for addr in addresses]


def read_body_input(*, body: str | None, body_file: str | None) -> str:
    """Resolve message body text from `--body` or `--body-file` (supports `-` for stdin)."""
    if body is not None and body_file is not None:
        raise HotmailError("Specify either `--body` or `--body-file`, not both.")
    if body is not None:
        return body
    if body_file is not None:
        if body_file == "-":
            return sys.stdin.read()
        path = Path(body_file).expanduser()
        try:
            return path.read_text(encoding="utf-8")
        except OSError as exc:
            raise HotmailError(f"Failed to read body file {path}: {exc}") from exc
    raise HotmailError("Provide message body via `--body` or `--body-file`.")


def _parse_retry_after(header_value: str | None) -> float | None:
    if not header_value:
        return None
    try:
        return max(1.0, min(float(header_value.strip()), 30.0))
    except ValueError:
        return None


def _extract_graph_error(raw: bytes, status: int) -> tuple[str, str]:
    try:
        parsed = json.loads(raw.decode("utf-8"))
        if isinstance(parsed, dict) and isinstance(parsed.get("error"), dict):
            err = parsed["error"]
            return str(err.get("code", f"HTTP_{status}")), str(
                err.get("message", "Unknown Graph API error")
            )
    except (UnicodeDecodeError, json.JSONDecodeError):
        pass
    text = raw.decode("utf-8", errors="replace").strip()
    return f"HTTP_{status}", text or f"HTTP {status}"


def _parse_recipient(raw: Any) -> EmailAddress:
    if not isinstance(raw, dict):
        return EmailAddress(name="", address="")
    email_obj = raw.get("emailAddress")
    if not isinstance(email_obj, dict):
        return EmailAddress(name="", address="")
    return EmailAddress(
        name=str(email_obj.get("name", "")).strip(),
        address=str(email_obj.get("address", "")).strip(),
    )


def _parse_recipients(raw: Any) -> tuple[EmailAddress, ...]:
    if not isinstance(raw, list):
        return ()
    return tuple(_parse_recipient(item) for item in raw if isinstance(item, dict))


def _parse_message_summary(item: Mapping[str, Any]) -> MessageSummary:
    return MessageSummary(
        id=str(item.get("id", "")),
        received_at=str(item.get("receivedDateTime", "")),
        sender=_parse_recipient(item.get("from")),
        subject=str(item.get("subject", "")),
        is_read=bool(item.get("isRead", False)),
        has_attachments=bool(item.get("hasAttachments", False)),
        preview=re.sub(r"\s+", " ", str(item.get("bodyPreview", ""))).strip(),
        conversation_id=str(item.get("conversationId", "")),
    )


def _parse_draft_summary(
    raw: Mapping[str, Any], *, fallback_content_type: str
) -> DraftSummary:
    raw_body = raw.get("body")
    body_type = (
        str(raw_body.get("contentType", fallback_content_type)).lower()
        if isinstance(raw_body, Mapping)
        else fallback_content_type
    )
    return DraftSummary(
        id=str(raw.get("id", "")),
        subject=str(raw.get("subject", "")),
        to=_parse_recipients(raw.get("toRecipients")),
        cc=_parse_recipients(raw.get("ccRecipients")),
        bcc=_parse_recipients(raw.get("bccRecipients")),
        body_content_type=body_type,
        web_link=str(raw.get("webLink", "")),
        conversation_id=str(raw.get("conversationId", "")),
        is_draft=bool(raw.get("isDraft", True)),
    )


class _TextExtractor(HTMLParser):
    """Minimal HTML-to-text fallback using the standard library."""

    _SKIP_TAGS = frozenset({"script", "style", "head", "title"})
    _BLOCK_TAGS = frozenset(
        {
            "p",
            "div",
            "br",
            "li",
            "tr",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
            "blockquote",
            "hr",
        }
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        if lower in self._SKIP_TAGS:
            self._skip_depth += 1
        elif self._skip_depth == 0 and lower in self._BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif self._skip_depth == 0 and lower in self._BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(data)

    def get_text(self) -> str:
        raw = "".join(self._chunks).replace("\r\n", "\n")
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw.splitlines()]
        collapsed = "\n".join(lines)
        return re.sub(r"\n{3,}", "\n\n", collapsed).strip()


def html_to_text(html: str) -> str:
    """Convert an HTML email body into readable plain text."""
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    return parser.get_text()


# --- Formatting ---------------------------------------------------------------


def _format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.1f} MB"


def _format_timestamp(iso_ts: str) -> str:
    if not iso_ts:
        return ""
    try:
        dt = datetime.fromisoformat(iso_ts)
        return dt.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
    except ValueError:
        return iso_ts


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def _print_message_summaries(messages: Sequence[MessageSummary]) -> None:
    if not messages:
        print("No messages found.")
        return
    for msg in messages:
        flags = []
        if not msg.is_read:
            flags.append("UNREAD")
        if msg.has_attachments:
            flags.append("ATT")
        flag_str = f" [{' '.join(flags)}]" if flags else ""
        print(
            f"{_format_timestamp(msg.received_at)}{flag_str} | {msg.sender.format_display()}"
        )
        print(f"  Subject: {msg.subject or '(no subject)'}")
        if msg.preview:
            print(f"  Preview: {msg.preview[:140]}")
        print(f"  ID:      {msg.id}")


def _print_message_previews(previews: Sequence[MessagePreview]) -> None:
    for msg in previews:
        read_state = "read" if msg.is_read else "unread"
        print(
            f"  - {_format_timestamp(msg.received_at)} [{read_state}] | "
            f"{msg.sender.format_display()}"
        )
        print(f"    Subject: {msg.subject or '(no subject)'}")
        print(f"    ID:      {msg.id}")


def _print_message_detail(msg: MessageDetail) -> None:
    print(f"Subject: {msg.subject or '(no subject)'}")
    print(f"From:    {msg.sender.format_display()}")
    if msg.to:
        print(f"To:      {', '.join(r.format_display() for r in msg.to)}")
    if msg.cc:
        print(f"Cc:      {', '.join(r.format_display() for r in msg.cc)}")
    print(f"Date:    {_format_timestamp(msg.received_at)}")
    print(f"Read:    {'yes' if msg.is_read else 'no'}")
    print(f"ID:      {msg.id}")
    if msg.attachments:
        print("Attachments:")
        for att in msg.attachments:
            inline_note = " (inline)" if att.is_inline else ""
            print(
                f"  - {att.name} ({att.content_type}, {_format_size(att.size)}){inline_note}"
            )
    print("-" * 60)
    print(msg.body or "(empty body)")


# --- Commands -----------------------------------------------------------------


def _require_client(
    paths: AppPaths, client_id_override: str | None = None
) -> SafeGraphClient:
    client_id = resolve_client_id(paths, client_id_override)
    tokens = load_tokens(paths)
    if tokens is None:
        raise AuthError(
            f"Not signed in (no token file at {paths.token_file}). Run `login` first."
        )
    return SafeGraphClient(paths, client_id, tokens)


def _dedupe_ids(message_ids: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for raw in message_ids:
        cleaned = raw.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            ordered.append(cleaned)
    if not ordered:
        raise HotmailError("Provide at least one message ID.")
    return ordered


def _handle_mutation_gate(
    *,
    action: str,
    dry_run: bool,
    yes: bool,
    as_json: bool,
    preview_payload: Mapping[str, Any],
    human_summary: str,
    previews: Sequence[MessagePreview] = (),
) -> int | None:
    """Enforce `--dry-run` / `--yes` safety gate for all mutating commands.

    Returns ``0`` for `--dry-run`, ``2`` when `--yes` is omitted (refusing mutation
    while still showing the preview), or ``None`` when execution is confirmed.
    """
    if dry_run or not yes:
        confirmation_required = not dry_run
        payload: dict[str, Any] = {
            "action": action,
            "dryRun": True,
            "executed": False,
            "confirmationRequired": confirmation_required,
            **preview_payload,
        }
        if confirmation_required:
            payload["hint"] = (
                "Pass `--yes` to execute this action after verifying the preview "
                "(or `--dry-run` to preview with exit code 0)."
            )
        if as_json:
            _print_json(payload)
        else:
            prefix = "[DRY RUN]" if dry_run else "[CONFIRMATION REQUIRED]"
            print(f"{prefix} {human_summary}")
            if previews:
                _print_message_previews(previews)
            if confirmation_required:
                print(
                    "Refusing to mutate without `--yes`. Re-run with `--yes` to execute "
                    "or `--dry-run` to preview.",
                    file=sys.stderr,
                )
        return 0 if dry_run else 2
    return None


def cmd_login(args: argparse.Namespace, paths: AppPaths) -> int:
    client_id = resolve_client_id(paths, args.client_id)
    if args.client_id and not args.no_save_client_id:
        save_client_id(paths, client_id)

    tokens = device_code_login(client_id)
    save_tokens(paths, tokens)

    client = SafeGraphClient(paths, client_id, tokens)
    profile = client.get_profile()
    account = str(profile.get("mail") or profile.get("userPrincipalName") or "")
    display_name = str(profile.get("displayName") or "")
    payload = {
        "authenticated": True,
        "account": account,
        "displayName": display_name,
        "scopes": list(SCOPES),
        "tokenFile": str(paths.token_file),
    }
    if args.json:
        _print_json(payload)
    else:
        print(f"Signed in as {display_name} <{account}>")
        print(f"Scopes: {', '.join(SCOPES)} (no Mail.Send)")
        print(f"Tokens saved to {paths.token_file} (0600)")
    return 0


def cmd_logout(args: argparse.Namespace, paths: AppPaths) -> int:
    removed = clear_tokens(paths, remove_config=args.all)
    payload = {
        "loggedOut": True,
        "removed": removed,
        "removedConfig": bool(args.all),
    }
    if args.json:
        _print_json(payload)
    elif removed:
        extra = " and config" if args.all else ""
        print(f"Removed local Hotmail tokens{extra}.")
    else:
        print("No local Hotmail tokens were stored.")
    return 0


def cmd_status(args: argparse.Namespace, paths: AppPaths) -> int:
    try:
        client_id = resolve_client_id(paths, args.client_id)
    except ConfigError as exc:
        payload: dict[str, Any] = {
            "configured": False,
            "authenticated": False,
            "configDir": str(paths.config_dir),
            "error": str(exc),
        }
        if args.json:
            _print_json(payload)
        else:
            print(f"Configured:    no ({exc})")
            print(f"Config dir:    {paths.config_dir}")
        return 1

    tokens = load_tokens(paths)
    if tokens is None:
        payload = {
            "configured": True,
            "authenticated": False,
            "configDir": str(paths.config_dir),
            "tokenFile": str(paths.token_file),
        }
        if args.json:
            _print_json(payload)
        else:
            print("Configured:    yes")
            print("Authenticated: no (run `login`)")
            print(f"Config dir:    {paths.config_dir}")
        return 1

    client = SafeGraphClient(paths, client_id, tokens)
    profile = client.get_profile()
    expires_iso = datetime.fromtimestamp(client.tokens.expires_at, tz=UTC).isoformat()
    account = str(profile.get("mail") or profile.get("userPrincipalName") or "")
    display_name = str(profile.get("displayName") or "")
    has_write = client.tokens.has_write_scope()
    payload = {
        "configured": True,
        "authenticated": True,
        "account": account,
        "displayName": display_name,
        "scopes": client.tokens.scope.split(),
        "hasWriteScope": has_write,
        "accessTokenExpiresAt": expires_iso,
        "configDir": str(paths.config_dir),
    }
    if args.json:
        _print_json(payload)
    else:
        print("Configured:    yes")
        print(f"Authenticated: yes ({display_name} <{account}>)")
        print(f"Scopes:        {client.tokens.scope}")
        if not has_write:
            print(
                "Note:          Token lacks Mail.ReadWrite; re-run `login` to enable organize/draft commands."
            )
        print(f"Token expires: {expires_iso} (auto-refreshes)")
        print(f"Config dir:    {paths.config_dir}")
    return 0


def cmd_folders(args: argparse.Namespace, paths: AppPaths) -> int:
    client = _require_client(paths, args.client_id)
    folders = client.list_folders(limit=args.limit)
    if args.json:
        _print_json([f.to_dict() for f in folders])
    else:
        for folder in folders:
            print(
                f"{folder.display_name} "
                f"(unread: {folder.unread_count}, total: {folder.total_count}) | id={folder.id}"
            )
    return 0


def cmd_list(args: argparse.Namespace, paths: AppPaths) -> int:
    client = _require_client(paths, args.client_id)
    messages = client.list_messages(
        folder=args.folder,
        limit=args.limit,
        unread=args.unread,
        since=args.since,
        until=args.until,
    )
    if args.json:
        _print_json([m.to_dict() for m in messages])
    else:
        _print_message_summaries(messages)
    return 0


def cmd_search(args: argparse.Namespace, paths: AppPaths) -> int:
    client = _require_client(paths, args.client_id)
    messages = client.search_messages(
        query=args.query,
        sender=args.sender,
        subject=args.subject,
        since=args.since,
        until=args.until,
        has_attachments=args.has_attachments,
        odata_filter=args.odata_filter,
        folder=args.folder,
        limit=args.limit,
    )
    if args.json:
        _print_json([m.to_dict() for m in messages])
    else:
        _print_message_summaries(messages)
    return 0


def cmd_read(args: argparse.Namespace, paths: AppPaths) -> int:
    client = _require_client(paths, args.client_id)
    detail = client.read_message(
        args.message_id,
        prefer_html=args.html,
        max_chars=args.max_chars,
    )
    if args.json:
        _print_json(detail.to_dict())
    else:
        _print_message_detail(detail)
    return 0


def cmd_mark(args: argparse.Namespace, paths: AppPaths) -> int:
    client = _require_client(paths, args.client_id)
    ids = _dedupe_ids(args.message_ids)
    target_read = bool(args.mark_read)
    state_label = "read" if target_read else "unread"

    if args.dry_run or not args.yes:
        previews = [client.get_message_preview(mid) for mid in ids]
        gate_rc = _handle_mutation_gate(
            action="mark",
            dry_run=args.dry_run,
            yes=args.yes,
            as_json=args.json,
            preview_payload={
                "isRead": target_read,
                "targets": [p.to_dict() for p in previews],
            },
            human_summary=f"Would mark {len(previews)} message(s) as {state_label}:",
            previews=previews,
        )
        assert gate_rc is not None
        return gate_rc

    results = [client.mark_message(mid, is_read=target_read) for mid in ids]
    if args.json:
        _print_json(
            {
                "action": "mark",
                "executed": True,
                "isRead": target_read,
                "results": results,
            }
        )
    else:
        for item in results:
            print(
                f"Marked as {state_label}: {item['subject'] or '(no subject)'} ({item['id']})"
            )
    return 0


def _run_move_command(
    *,
    action: str,
    destination: str,
    message_ids: Sequence[str],
    dry_run: bool,
    yes: bool,
    as_json: bool,
    client_id_override: str | None,
    paths: AppPaths,
    soft_delete: bool = False,
) -> int:
    client = _require_client(paths, client_id_override)
    ids = _dedupe_ids(message_ids)
    dest = _normalize_destination_folder(destination)

    if dry_run or not yes:
        previews = [client.get_message_preview(mid) for mid in ids]
        summary = (
            f"Would soft-delete {len(previews)} message(s) to `{dest}` (recoverable in Deleted Items):"
            if soft_delete
            else f"Would move {len(previews)} message(s) to `{dest}`:"
        )
        preview_payload: dict[str, Any] = {
            "destination": dest,
            "targets": [p.to_dict() for p in previews],
        }
        if soft_delete:
            preview_payload["softDelete"] = True
        gate_rc = _handle_mutation_gate(
            action=action,
            dry_run=dry_run,
            yes=yes,
            as_json=as_json,
            preview_payload=preview_payload,
            human_summary=summary,
            previews=previews,
        )
        assert gate_rc is not None
        return gate_rc

    results = [
        client.soft_delete_message(mid)
        if soft_delete
        else client.move_message(mid, destination=dest)
        for mid in ids
    ]
    payload: dict[str, Any] = {
        "action": action,
        "executed": True,
        "destination": dest,
        "results": results,
    }
    if soft_delete:
        payload["softDelete"] = True

    if as_json:
        _print_json(payload)
    else:
        verb = "Soft-deleted to" if soft_delete else "Moved to"
        for item in results:
            print(
                f"{verb} {dest}: {item['subject'] or '(no subject)'} "
                f"(new ID: {item['newId']})"
            )
    return 0


def cmd_move(args: argparse.Namespace, paths: AppPaths) -> int:
    return _run_move_command(
        action="move",
        destination=args.to,
        message_ids=args.message_ids,
        dry_run=args.dry_run,
        yes=args.yes,
        as_json=args.json,
        client_id_override=args.client_id,
        paths=paths,
    )


def cmd_archive(args: argparse.Namespace, paths: AppPaths) -> int:
    return _run_move_command(
        action="archive",
        destination="archive",
        message_ids=args.message_ids,
        dry_run=args.dry_run,
        yes=args.yes,
        as_json=args.json,
        client_id_override=args.client_id,
        paths=paths,
    )


def cmd_delete(args: argparse.Namespace, paths: AppPaths) -> int:
    return _run_move_command(
        action="delete",
        destination="deleteditems",
        message_ids=args.message_ids,
        dry_run=args.dry_run,
        yes=args.yes,
        as_json=args.json,
        client_id_override=args.client_id,
        paths=paths,
        soft_delete=True,
    )


def cmd_draft_create(args: argparse.Namespace, paths: AppPaths) -> int:
    to_addrs = parse_address_list(args.to)
    if not to_addrs:
        raise HotmailError("Provide at least one recipient via `--to`.")
    cc_addrs = parse_address_list(args.cc)
    bcc_addrs = parse_address_list(args.bcc)
    body_text = read_body_input(body=args.body, body_file=args.body_file)
    content_type = "HTML" if args.html else "Text"

    if args.dry_run or not args.yes:
        preview_payload: dict[str, Any] = {
            "draft": {
                "to": to_addrs,
                "cc": cc_addrs,
                "bcc": bcc_addrs,
                "subject": args.subject,
                "bodyContentType": content_type,
                "bodyPreview": body_text[:300],
                "bodyLength": len(body_text),
            },
            "sent": False,
        }
        gate_rc = _handle_mutation_gate(
            action="draft.create",
            dry_run=args.dry_run,
            yes=args.yes,
            as_json=args.json,
            preview_payload=preview_payload,
            human_summary=(
                f"Would create draft (NOT sent) to {', '.join(to_addrs)} "
                f"with subject {args.subject!r} ({len(body_text)} chars, {content_type})."
            ),
        )
        assert gate_rc is not None
        return gate_rc

    client = _require_client(paths, args.client_id)
    draft = client.create_draft(
        to=to_addrs,
        cc=cc_addrs,
        bcc=bcc_addrs,
        subject=args.subject,
        body=body_text,
        is_html=args.html,
    )
    if args.json:
        _print_json(
            {
                "action": "draft.create",
                "executed": True,
                "draft": draft.to_dict(),
            }
        )
    else:
        print(f"Created draft (not sent): {draft.subject or '(no subject)'}")
        print(f"  To: {', '.join(r.format_display() for r in draft.to)}")
        print(f"  ID: {draft.id}")
        if draft.web_link:
            print(f"  Web: {draft.web_link}")
    return 0


def cmd_draft_reply(args: argparse.Namespace, paths: AppPaths) -> int:
    body_text = read_body_input(body=args.body, body_file=args.body_file)
    content_type = "HTML" if args.html else "Text"
    client = _require_client(paths, args.client_id)

    if args.dry_run or not args.yes:
        target = client.get_message_preview(args.message_id)
        mode = "reply-all" if args.reply_all else "reply"
        gate_rc = _handle_mutation_gate(
            action="draft.reply",
            dry_run=args.dry_run,
            yes=args.yes,
            as_json=args.json,
            preview_payload={
                "replyAll": bool(args.reply_all),
                "target": target.to_dict(),
                "bodyContentType": content_type,
                "bodyPreview": body_text[:300],
                "bodyLength": len(body_text),
                "sent": False,
            },
            human_summary=(
                f"Would create {mode} draft (NOT sent, {len(body_text)} chars, {content_type}) "
                "for message:"
            ),
            previews=[target],
        )
        assert gate_rc is not None
        return gate_rc

    draft = client.create_reply_draft(
        args.message_id,
        body=body_text,
        reply_all=args.reply_all,
        is_html=args.html,
    )
    if args.json:
        _print_json(
            {
                "action": "draft.reply",
                "executed": True,
                "replyAll": bool(args.reply_all),
                "draft": draft.to_dict(),
            }
        )
    else:
        print(f"Created reply draft (not sent): {draft.subject or '(no subject)'}")
        if draft.to:
            print(f"  To: {', '.join(r.format_display() for r in draft.to)}")
        print(f"  ID: {draft.id}")
        if draft.web_link:
            print(f"  Web: {draft.web_link}")
    return 0


# --- CLI parser ---------------------------------------------------------------


def _add_mutation_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview affected message(s) and planned action without mutating anything.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Confirm and execute the mutation (required unless --dry-run is set).",
    )
    parser.add_argument("--json", action="store_true", help="Output JSON.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hotmail",
        description=(
            "Hotmail / Outlook.com CLI via Microsoft Graph API "
            "(Mail.ReadWrite; no sending, soft-delete only)."
        ),
    )
    parser.add_argument(
        "--client-id",
        default=None,
        help=f"Azure Application (client) ID (overrides {CLIENT_ID_ENV} and config.toml).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_login = sub.add_parser(
        "login",
        help="Sign in via OAuth 2.0 Device Code Flow (Mail.ReadWrite, no Mail.Send).",
    )
    p_login.add_argument(
        "--client-id",
        default=argparse.SUPPRESS,
        help=f"Azure Application (client) ID (overrides {CLIENT_ID_ENV} and config.toml).",
    )
    p_login.add_argument(
        "--no-save-client-id",
        action="store_true",
        help="Do not save --client-id into config.toml.",
    )
    p_login.add_argument("--json", action="store_true", help="Output JSON.")
    p_login.set_defaults(handler=cmd_login)

    p_logout = sub.add_parser("logout", help="Delete locally stored OAuth tokens.")
    p_logout.add_argument(
        "--all",
        action="store_true",
        help="Also remove saved config.toml (client_id).",
    )
    p_logout.add_argument("--json", action="store_true", help="Output JSON.")
    p_logout.set_defaults(handler=cmd_logout)

    p_status = sub.add_parser(
        "status", help="Verify configuration, token refresh, scopes, and account."
    )
    p_status.add_argument("--json", action="store_true", help="Output JSON.")
    p_status.set_defaults(handler=cmd_status)

    p_folders = sub.add_parser(
        "folders", help="List mail folders with unread/total counts."
    )
    p_folders.add_argument(
        "--limit", type=int, default=50, help="Max folders to return."
    )
    p_folders.add_argument("--json", action="store_true", help="Output JSON.")
    p_folders.set_defaults(handler=cmd_folders)

    p_list = sub.add_parser("list", help="List recent messages.")
    p_list.add_argument(
        "--folder",
        default="inbox",
        help="Folder name/ID (default: inbox; use `all` for all folders).",
    )
    p_list.add_argument("--limit", type=int, default=20, help="Max messages to return.")
    p_list.add_argument("--unread", action="store_true", help="Only unread messages.")
    p_list.add_argument(
        "--since", default=None, help="Filter received on/after YYYY-MM-DD (UTC)."
    )
    p_list.add_argument(
        "--until", default=None, help="Filter received on/before YYYY-MM-DD (UTC)."
    )
    p_list.add_argument("--json", action="store_true", help="Output JSON.")
    p_list.set_defaults(handler=cmd_list)

    p_search = sub.add_parser(
        "search", help="Search messages via KQL ($search) or OData ($filter)."
    )
    p_search.add_argument(
        "query",
        nargs="?",
        default=None,
        help="Free-text or KQL query (e.g. 'stripe invoice' or 'from:apple receipt').",
    )
    p_search.add_argument(
        "--from", dest="sender", default=None, help="Filter sender (KQL from:)."
    )
    p_search.add_argument(
        "--subject", default=None, help="Filter subject (KQL subject:)."
    )
    p_search.add_argument("--since", default=None, help="Received on/after YYYY-MM-DD.")
    p_search.add_argument(
        "--until", default=None, help="Received on/before YYYY-MM-DD."
    )
    p_search.add_argument(
        "--has-attachments",
        action="store_true",
        help="Only messages with attachments.",
    )
    p_search.add_argument(
        "--odata-filter",
        default=None,
        help="Raw OData $filter expression (cannot be combined with KQL search args).",
    )
    p_search.add_argument(
        "--folder",
        default="all",
        help="Folder name/ID (default: all folders).",
    )
    p_search.add_argument(
        "--limit", type=int, default=20, help="Max messages to return."
    )
    p_search.add_argument("--json", action="store_true", help="Output JSON.")
    p_search.set_defaults(handler=cmd_search)

    p_read = sub.add_parser(
        "read", help="Read a single message by ID (includes attachment metadata)."
    )
    p_read.add_argument(
        "message_id", help="Microsoft Graph message ID from `list` or `search`."
    )
    p_read.add_argument(
        "--html",
        action="store_true",
        help="Return raw HTML body instead of plain text.",
    )
    p_read.add_argument(
        "--max-chars",
        type=int,
        default=None,
        help="Truncate body output to N characters.",
    )
    p_read.add_argument("--json", action="store_true", help="Output JSON.")
    p_read.set_defaults(handler=cmd_read)

    # --- Safe mutating commands ---

    p_mark = sub.add_parser("mark", help="Mark one or more messages read or unread.")
    p_mark.add_argument("message_ids", nargs="+", help="One or more Graph message IDs.")
    mark_group = p_mark.add_mutually_exclusive_group(required=True)
    mark_group.add_argument(
        "--read", dest="mark_read", action="store_true", help="Mark as read."
    )
    mark_group.add_argument(
        "--unread", dest="mark_read", action="store_false", help="Mark as unread."
    )
    _add_mutation_flags(p_mark)
    p_mark.set_defaults(handler=cmd_mark)

    p_move = sub.add_parser("move", help="Move one or more messages to another folder.")
    p_move.add_argument("message_ids", nargs="+", help="One or more Graph message IDs.")
    p_move.add_argument(
        "--to",
        required=True,
        help="Destination well-known folder (archive, inbox, junkemail, deleteditems, ...) or folder ID.",
    )
    _add_mutation_flags(p_move)
    p_move.set_defaults(handler=cmd_move)

    p_archive = sub.add_parser(
        "archive",
        help="Archive one or more messages (shortcut for `move --to archive`).",
    )
    p_archive.add_argument(
        "message_ids", nargs="+", help="One or more Graph message IDs."
    )
    _add_mutation_flags(p_archive)
    p_archive.set_defaults(handler=cmd_archive)

    p_delete = sub.add_parser(
        "delete",
        help="Soft-delete one or more messages by moving them to Deleted Items (recoverable).",
    )
    p_delete.add_argument(
        "message_ids", nargs="+", help="One or more Graph message IDs."
    )
    _add_mutation_flags(p_delete)
    p_delete.set_defaults(handler=cmd_delete)

    p_draft = sub.add_parser(
        "draft", help="Create email drafts in Drafts (never sends)."
    )
    draft_sub = p_draft.add_subparsers(dest="draft_command", required=True)

    p_draft_create = draft_sub.add_parser(
        "create", help="Create a new draft message (not sent)."
    )
    p_draft_create.add_argument(
        "--to",
        action="append",
        required=True,
        help="Recipient email(s); repeat or comma-separate.",
    )
    p_draft_create.add_argument(
        "--cc",
        action="append",
        default=None,
        help="CC email(s); repeat or comma-separate.",
    )
    p_draft_create.add_argument(
        "--bcc",
        action="append",
        default=None,
        help="BCC email(s); repeat or comma-separate.",
    )
    p_draft_create.add_argument("--subject", required=True, help="Draft subject line.")
    create_body = p_draft_create.add_mutually_exclusive_group(required=True)
    create_body.add_argument("--body", default=None, help="Draft body text.")
    create_body.add_argument(
        "--body-file",
        default=None,
        help="Read draft body from file (or `-` for stdin).",
    )
    p_draft_create.add_argument(
        "--html", action="store_true", help="Treat body as HTML instead of plain text."
    )
    _add_mutation_flags(p_draft_create)
    p_draft_create.set_defaults(handler=cmd_draft_create)

    p_draft_reply = draft_sub.add_parser(
        "reply", help="Create a reply draft linked to an existing message (not sent)."
    )
    p_draft_reply.add_argument(
        "message_id", help="Microsoft Graph message ID to reply to."
    )
    reply_body = p_draft_reply.add_mutually_exclusive_group(required=True)
    reply_body.add_argument("--body", default=None, help="Reply draft body text.")
    reply_body.add_argument(
        "--body-file",
        default=None,
        help="Read reply draft body from file (or `-` for stdin).",
    )
    p_draft_reply.add_argument(
        "--reply-all",
        action="store_true",
        help="Create a reply-all draft (`createReplyAll`).",
    )
    p_draft_reply.add_argument(
        "--html", action="store_true", help="Treat body as HTML instead of plain text."
    )
    _add_mutation_flags(p_draft_reply)
    p_draft_reply.set_defaults(handler=cmd_draft_reply)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    paths = resolve_paths()
    try:
        return int(args.handler(args, paths))
    except HotmailError as exc:
        if getattr(args, "json", False):
            _print_json({"error": str(exc)})
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
