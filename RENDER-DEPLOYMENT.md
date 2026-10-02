# Ready2Care deployment preparation

Prepared October 1, 2026. This file prepares deployment; it does not publish the site or authorize a paid hosting purchase.

## Proposed service

Render Python web service, one instance, on a Hobby workspace with the smallest paid web-service compute option. Listed starting cost: $7 USD/month compute plus $0.25 USD/month for a 1 GB persistent disk. Taxes, bandwidth over the included allowance, additional build usage, and email-provider charges are separate. Recheck the creation screen before committing. Do not use a static site or an ephemeral free service for membership storage.

Official references: https://render.com/pricing , https://render.com/docs/web-services , https://render.com/docs/disks , https://render.com/docs/custom-domains .

## Deployment settings

Put only the contents of this Ready2Care folder into the website repository. Do not upload the chat workspace, private local database, credentials, or downloaded member drafts. Use a private repository for the paid learning material. Confirm repository access before connecting Render.

- Language: Python 3.11 or newer.
- Build command: `pip install -r requirements.txt`
- Start command: `python production.py`
- Health-check path: `/api/status`
- Persistent disk: 1 GB mounted at `/var/data`.
- `READY2CARE_DB`: `/var/data/ready2care.sqlite3`.
- `READY2CARE_URL`: the actual generated HTTPS service URL during initial checks; change to `https://martinezready2care.com` after connecting and verifying the domain.
- `READY2CARE_ADMIN_EMAIL`: `mariaritchie1980@outlook.com`.
- `PORT`: provided by the host; the entry point uses it automatically.

`production.py` requires HTTPS configuration and a database outside the source folder, initializes the database at runtime, binds to the host's assigned port, and requires Waitress. It does not use the development server as a fallback. Attaching the persistent disk is a dashboard step; a database path alone does not create persistent storage.

## Accounts and messages

The local private database is intentionally excluded from the website package and repository. Decide between a new production installation or a separately authorized, secure migration of existing accounts/messages. A new installation will not contain the local administrator login. Create the production administrator with the private one-use setup procedure described in ACCOUNT-SETUP.md. Never add database files or setup tokens to GitHub, public pages, or logs.

Use SQLite's backup API to make consistent database backups; store protected copies outside this service. Verify restoration with an isolated copy. Do not treat a hosting disk snapshot as a tested database backup.

## Domain and enrollment

The signed-in Northwest account confirms martinezready2care.com is active. Keep the domain there. Add it to the new web service, then apply only the website DNS records supplied by Render. Preserve Northwest email MX, SPF, DKIM, and DMARC records. Verify HTTPS, both intended domain variants, admin login, access protection, and message persistence after restart.

Square is selected in site-settings.json. Its saved payment link does not activate accounts automatically. Keep enrollment closed until account-linked Square confirmation, verification email delivery, and the actual end-to-end enrollment flow have been tested. SMTP credentials belong only in the hosting service's private environment settings.
