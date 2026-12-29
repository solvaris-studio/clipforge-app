# Security policy

## Supported versions

Security fixes go into the latest release only. Please update to the newest version on the [Releases page](https://github.com/solvaris-studio/clipforge-app/releases/latest) before reporting.

## Reporting a vulnerability

Please **do not** open a public issue for a security problem.

Report it privately through GitHub instead: on the repository's **Security** tab, choose **Report a vulnerability**. Include:

- the version (shown in the update check, or in `portable.json` in the portable package),
- what an attacker can do and from where (the same PC, the local network, or the internet),
- the steps to reproduce it.

You should get an answer within a week. Once a fix is released, the advisory is published with credit to you, unless you prefer to stay anonymous.

## How ClipForge is meant to be exposed

Knowing the intended setup helps judge whether something is a vulnerability:

- The web app listens on `127.0.0.1` by default, and every request needs the access token that is printed at startup, or a cookie set from it.
- `--lan` mode, the Tailscale address and paired devices (phone, NAS) are opt-in. Paired devices get their own token that can be revoked, and some actions stay limited to the PC itself (pairing, replacing the access token, choosing the backup folder, restoring a backup).
- The server answers only to names it knows: this PC (`127.0.0.1`, `localhost`), the Tailscale address when that is on, and in `--lan` mode any IP address plus the computer's name. If you put your own domain or tunnel in front of it, add the name to the `CLIPFORGE_TRUSTED_HOSTS` environment variable (comma separated).
- Pages are sent with a Content-Security-Policy that allows no outside source, and they cannot be embedded in another site. Inline scripts are still allowed, because the UI uses them, so text from outside must be escaped before it enters the page.
- The access token leaves the address bar right after the first load.
- API keys (Discord, Gemini, Twitch, OBS) are read from Windows Credential Manager first, then from `.env`. Settings, System diagnostics offers to move keys out of `.env`.
- The YouTube sign-in (`youtube_token.json`) and TikTok cookies (`tiktok_cookies.txt`) are encrypted with Windows DPAPI for the current user. A copy taken to another PC or account cannot be read. This does not protect against a program that already runs as you. To go back to plain files, run `my_scripts/tools/migrate_secrets_to_vault.py --restore`, or set `CLIPFORGE_PLAIN_SECRETS=1`.
- `client_secret.json` and the encrypted settings backups are not covered by DPAPI: the first is your own Google Cloud client, the second uses the password you chose.
- Data sources loaded from a URL may not point to this PC or the home network, also not through a redirect. `CLIPFORGE_ALLOW_PRIVATE_URLS=1` turns that check off.
- ClipForge is not designed to be exposed directly to the internet. Use a VPN such as Tailscale for remote access.
