# MAPID CRM demo (Update 43)

This is an isolated fictional-data client demonstration, not a production deployment.
The original local CRM and its SQLite file MUST NOT be copied into this project.

## Repository and Vercel
1. Create a new private GitHub repository and add only the files in this folder.
2. Import that repository as a NEW Vercel project (not the MAPID website). Select
   the project root. Python detection uses app.py; keep the default output settings.
   Use a commercial-use plan appropriate for your client presentation.
3. In the Vercel project, connect a dedicated hosted PostgreSQL database (e.g.
   Neon via Marketplace). Do not use any existing production database. Add its
   encrypted connection URL as DATABASE_URL in the Vercel project environment.
4. Set MAPID_DEMO_SECRET from the generated local demo-settings.txt (32+ chars).
   Do not commit or send the secret/DB URL in chat. Keep the secret stable.
5. Deploy/redeploy. VERCEL_URL and VERCEL_PROJECT_PRODUCTION_URL are used as host
   allowlists. For a separate alias explicitly set MAPID_DEMO_HOST to its hostname
   without https:// or slash. Vercel HTTPS is required.
6. On the deployed URL sign in with generated credentials, then test two
   caller/counsellor accounts and application staff, including document upload.
   Do not disable Deployment Protection until the client access policy is reviewed.
   The generated credentials remain outside the Git repository.

## Scope and limitations
- API role restrictions and CSRF checks reused from 43; Secure cookies on HTTPS.
- PostgreSQL stores a bounded SQLite image in one protected row. A transaction
  lock serializes requests. This preserves demo workflow semantics across function
  invocations, but serializes reads and writes and is not a scalable production
  database. Maximum total database size 32 MiB. Files (max 3 MiB each) are in
  the private demo database; no malware scan. Use fictional documents only.
- A production migration must use normalized PostgreSQL tables + private object
  storage, independent security review, monitoring, backups, and capacity testing.
- No SMTP/OTP integration, real WhatsApp messaging, live payments, actual
  student data or domain/DNS change. WhatsApp only opens a draft; use a consenting
  controlled test number. No automatic client messages.
- 22 local workflow tests and a WSGI mock-storage smoke test passed. Actual
  PostgreSQL, Vercel build, client URL, concurrency, mobile UI require live QA.

## Update 44 - Application document desk
Two stages: private candidate files and country checklist. Destination presets
are suggestions only; staff must confirm the actual institution requirements.
Received files are not verified. Required files need another administrator's
review before office/payment handoff. Custom requirements belong to the case.
Manager requests are recorded in the admin queue, not sent externally.
The share package uses the previous customer-facing counselling summary plus
current recorded values and selected PDF/image files. Combined output is bounded
to demo size limits; originals remain available separately. Non-Western text
is preserved in the TXT if the portable PDF cannot render it. WhatsApp opens a
draft only; staff must attach the downloaded file and send manually.
No real documents should be uploaded to this demo. Production requires private
object storage, encryption/key management, retention policy and malware scanning.
