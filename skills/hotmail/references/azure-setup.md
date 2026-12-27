# Azure App Registration setup (personal Hotmail / Outlook.com)

This skill connects directly to Microsoft Graph using a **user-owned** Azure
App Registration with OAuth 2.0 Device Code Flow (public client — no client
secret required).

## 1. Create the App Registration

1. Open the Microsoft Entra / Azure Portal App Registrations page:
   <https://portal.azure.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade>
   Sign in with a Microsoft account (a free personal Microsoft account works;
   no paid Azure subscription is needed).
2. Click **New registration**.
3. Fill in:
   - **Name:** e.g. `hotmail-assistant-cli`
   - **Supported account types:** choose
     **"Personal Microsoft accounts only"** (or *"Accounts in any
     organizational directory and personal Microsoft accounts"*).
     Do **not** choose single-tenant organizational only.
   - **Redirect URI:** leave blank (not needed for Device Code Flow).
4. Click **Register**.
5. On the app's **Overview** page, copy the **Application (client) ID**
   (a UUID like `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`).

## 2. Enable public client flows (Device Code Flow)

1. In the left sidebar of your app, open **Authentication**.
2. Scroll to **Advanced settings** -> **Allow public client flows**.
3. Toggle **Enable the following mobile and desktop flows** to **Yes**.
4. Click **Save**.

## 3. Add minimal safe permissions (`Mail.ReadWrite`, NO `Mail.Send`)

1. In the left sidebar, open **API permissions**.
2. Click **Add a permission** -> **Microsoft Graph** -> **Delegated permissions**.
3. Search for and check:
   - `Mail.ReadWrite` (Read and write access to user mail — enables listing,
     reading, marking read/unread, moving/archiving, soft-deleting to Deleted
     Items, and saving drafts)
   - `User.Read` (Sign in and read user profile — usually already present)
   - `offline_access` (Maintain access to refresh tokens)
4. Click **Add permissions**.
   *(**Intentionally omit `Mail.Send`!** Without `Mail.Send`, neither the
   script nor a compromised token can send email on your behalf. Drafts are
   saved to your Drafts folder for you to review and send manually.)*

No admin consent is needed for personal Microsoft accounts; you will approve
these exact permissions during the first device-code sign-in.

## 4. Configure and sign in locally

Either export `HOTMAIL_CLIENT_ID` in your shell profile or pass `--client-id`
once during `login` (which saves it to `~/.config/hotmail-skill/config.toml`):

```bash
# Option A: pass once (saves to ~/.config/hotmail-skill/config.toml)
uv run skills/hotmail/scripts/hotmail.py login --client-id <YOUR-CLIENT-ID>

# Option B: environment variable (overrides config.toml)
export HOTMAIL_CLIENT_ID="<YOUR-CLIENT-ID>"
uv run skills/hotmail/scripts/hotmail.py login
```

*(If you previously logged in with `Mail.Read` only, add `Mail.ReadWrite` in
Azure **API permissions** and re-run `login` so your local token acquires the
write scope.)*

During `login`:
1. The script prints a verification URL (`https://microsoft.com/devicelogin`)
   and a short code.
2. Open the URL in your browser, enter the code, sign in with your Hotmail /
   Outlook.com account, and approve the permissions.
3. The script automatically completes, writes tokens to
   `~/.config/hotmail-skill/tokens.json` with `0600` permissions, and verifies
   the account via `GET /v1.0/me`.

Verify anytime with:

```bash
uv run skills/hotmail/scripts/hotmail.py status
```

## Storage locations

| File | Permissions | Contents |
|---|---|---|
| `~/.config/hotmail-skill/config.toml` | `0600` | `client_id` (non-secret app UUID) |
| `~/.config/hotmail-skill/tokens.json` | `0600` | OAuth access token + refresh token + expiry |

Override the directory with `HOTMAIL_CONFIG_DIR` (takes precedence) or
`XDG_CONFIG_HOME`. Never store these files inside any git repository.

To revoke access completely:
1. Run `uv run skills/hotmail/scripts/hotmail.py logout --all` to remove local files.
2. Optionally remove the app at <https://account.live.com/consent/Manage>.

## Common errors

- **`AADSTS7000218` (client assertion or client_secret required):**
  **Allow public client flows** is still disabled. Go to **Authentication** ->
  **Advanced settings** -> set **Allow public client flows** to **Yes** and Save.
- **`AADSTS50020` / `unauthorized_client` on `/consumers`:**
  The app's **Supported account types** does not include personal Microsoft
  accounts. Check the app manifest (`signInAudience` should be
  `PersonalMicrosoftAccount` or `AzureADandPersonalMicrosoftAccount`).
- **`invalid_grant` during refresh:**
  The refresh token expired (e.g. after long inactivity or a password change)
  or was revoked. Run `login` again.
- **`403 ErrorAccessDenied` on `mark`/`move`/`delete`/`draft`:**
  Your token was issued with `Mail.Read` instead of `Mail.ReadWrite` (or
  `Mail.ReadWrite` is missing from Azure **API permissions**). Add
  `Mail.ReadWrite` (Delegated) in Azure and re-run `login`.
