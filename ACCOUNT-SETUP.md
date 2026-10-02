# Ready2Care owner and membership setup

The local website now includes Admin Login, Member Login, Join Now, an account page, and an admin dashboard. Membership is $80 USD paid once, with no recurring subscription. Study pages require an administrator or a member whose payment has been confirmed by the server.

## Owner access

Your designated administrator email is **mariaritchie1980@outlook.com**. Use the private setup link supplied in the conversation to choose your own password. It expires after 24 hours and works once. Keep that link private. Passwords must contain 12–128 characters.

After setup, bookmark **http://127.0.0.1:8765/admin-login.html**. The admin dashboard shows member enrollment and payment status and links to all resources. A session lasts one day; you can log in again whenever the local server is running. Changing your password ends your other sessions.

This is a local website. It is not yet available from other devices or on the public internet. Public hosting is needed for access when this computer is off.

## Run the account-enabled website

Run `server.py`, not a static file server. Opening HTML files directly or uploading them to a static host does not provide authentication or protect paid resources.

For a fresh installation with Python 3.9 or later, open a terminal in this website folder:

```powershell
python -m pip install -r requirements.txt
$env:READY2CARE_URL='http://127.0.0.1:8765'
$env:READY2CARE_DB='C:/path/to/private/ready2care.sqlite3'
python server.py serve --port 8765
```

Choose a private database path outside the website folder. The current preview stores its database under the chat workspace's `work/private` folder. Back up that database securely: it contains account emails, password hashes, sessions, and payment references. It is excluded from the website download.

To generate a replacement owner setup link before the admin account exists, run `python server.py setup-admin` with the same website address and database settings. Creating a new link invalidates the previous one. After setup, the owner's local `python server.py reset-admin` command can recover admin access using private password prompts. Member email verification is implemented with expiring, one-use links. Email-based password recovery is not implemented yet.

## Previous Stripe integration (inactive; Square is selected)

Checkout is currently **unavailable**. New enrollment remains disabled until both email sending and checkout are configured. Existing pending accounts can log in and resend verification once email is connected. No payment is collected while checkout is unavailable.

Configure credentials privately in the server environment, never in HTML, JavaScript, draft files, or chat:

- `STRIPE_RESTRICTED_KEY`: a Stripe key with the required Checkout permissions.
- `STRIPE_WEBHOOK_SECRET`: signing secret for this website's payment webhook.
- `READY2CARE_LIVE_PAYMENTS`: `false` for testing; `true` only when live credentials and live webhooks are connected.
- `READY2CARE_URL`: the exact public HTTPS address on production hosting.
- `READY2CARE_DB`: a persistent, backed-up private database location.

Configure Stripe to deliver `checkout.session.completed`, `checkout.session.async_payment_succeeded`, `charge.refunded`, and `charge.dispute.created` to `/api/stripe/webhook`. Complete and verify a test payment, delayed payment, failed signature, full refund, and dispute before enabling live enrollment. Local checks used fixtures; no payment has been made to a real Stripe account.

The server fixes the amount at $80 USD and uses a one-time Checkout Session. Only a signed, matching paid confirmation unlocks access. A full refund or dispute suspends affected access; partial refunds retain access. Late checkout notifications cannot reactivate a revoked purchase. Dispute resolution requires owner reconciliation; it is not restored automatically. Taxes are not configured.

Public deployment still needs an HTTPS host, reliable server startup, private persistent storage and backups, payment account setup, recovery/support procedures, and published membership/refund/privacy terms. The server listens on localhost for use behind a properly configured HTTPS reverse proxy. Hosting and Stripe fees are separate from the membership price.

## Checks completed

120 pages checked for local links and JavaScript syntax. Account tests cover one-use admin setup, privilege boundaries, password sessions, CSRF and origin checks, protected content, fixed checkout price, signed payment confirmations, duplicate notifications, refunds, disputes, and rate limits.

Study content remains independent study support, with official DSHS and Washington role-specific source links. Ready2Care does not award approved training hours or professional certification.


## Verification email setup

Set `READY2CARE_SMTP_HOST`, `READY2CARE_SMTP_PORT` (587 for STARTTLS or 465 for TLS), `READY2CARE_SMTP_USER`, `READY2CARE_SMTP_PASSWORD`, and `READY2CARE_EMAIL_FROM` privately in the server environment. Use a provider-approved sender and a public HTTPS `READY2CARE_URL`; localhost links cannot be opened by customers on other devices. Verify domain authentication with the mail provider. Credentials must never be put in the site folder or shared in chat.

The signup sequence is account creation, verification email, explicit confirmation using a 24-hour one-use link, then Stripe Checkout. Only verified users can start checkout. An email failure leaves the account recoverable through login and resend; it never claims the message was sent. SMTP acceptance is not proof of inbox delivery. Test delivery to a real mailbox, expiration, resend, and the complete Stripe sandbox flow before opening enrollment.


Latest signup update: 39 account, verification, access, and simulated-checkout checks passed. Mail and Checkout calls were simulated; no real email or payment was made. Existing Stripe webhook logic was unchanged and its SDK-based regression suite could not be rerun because the old local dependency folder was unreadable. Real mail delivery and Stripe sandbox payment confirmation remain required before launch.


## Selected domain and payment provider

The owner supplied `martinezready2care.com` through their existing host and selected Square by providing `https://square.link/u/lKMkNLxt`. These are saved in `site-settings.json`. The admin dashboard links to the supplied checkout. The owner confirmed that the link has the correct business name and an $80 USD one-time charge. Square is selected; the earlier Stripe checkout remains inactive. A reusable Square payment link does not by itself bind a confirmed transaction to a member. Automated Square confirmation and email delivery must be connected before opening paid enrollment. Do not change the local preview URL to the production domain until deployment and HTTPS are configured.


## Support center and private messages

Open `support.html` for public FAQs and the signed-in member inbox. Pending accounts can request help before payment activation. The owner uses `admin-support.html` for all member conversations and can initiate a private conversation with an existing member. Subject/category search, unread counts, replies, close/reopen, and automatic 20-second refresh are included. Messages are stored in the private membership database, not browser storage, and persist across restarts. Browser tabs must remain open to refresh; email notifications and push alerts are not enabled. Back up the private database to preserve messages. Conversations should not contain client identifiers, payment card details, or passwords.

Support verification: 39 isolated-account messaging, authorization, privacy, persistence, status, and unread tests passed. Account/verification checks and website links/JavaScript checks were rerun. The admin dashboard now includes service-readiness checks; they describe configuration, not proof of successful real email delivery or completed public deployment.
