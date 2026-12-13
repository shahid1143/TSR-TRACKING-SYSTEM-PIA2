# PIA Technical Services Engineering — TSR Tracker

A starter Streamlit application for a centralized TSR register.

## Important before office use

This is an initial working MVP. It is not yet an approved PIA production system. Obtain IT/security approval before entering operational or confidential aviation records. Use a company-approved hosting environment where required.

## Features

- Supabase-backed shared TSR register
- Role-based access: admin, issuer, viewer
- Atomic sequential TSR numbering through a PostgreSQL function
- Aircraft, ATA, flight, defect, recommended action and issuing engineer fields
- Compliance deadline calculation
- Register search, compliance view, CSV and Excel exports
- Optional Groq AI assistant

## Step 1 — Create Supabase project

1. Go to https://supabase.com and create a project.
2. Open Project Settings → API.
3. Copy the Project URL, anon/public key, and service_role key.
4. Keep the service_role key private.

## Step 2 — Create database

1. In Supabase, open SQL Editor.
2. Open `database/schema.sql` from this project.
3. Paste the full SQL and click Run.
4. This creates the TSR tables and atomic numbering function.

## Step 3 — Create user accounts

1. In Supabase, open Authentication → Users.
2. Add each employee as a user with their office email and a temporary password.
3. Open Table Editor → `profiles`.
4. Add a row for each user:
   - `email`: same lowercase email used in Authentication
   - `full_name`: employee's name
   - `role`: `admin`, `issuer`, or `viewer`
   - `active`: `true`
5. Change temporary passwords through an approved process.

Only administrators should be able to create or change profiles. The app's profile table is read by the server using the secret service-role key.

## Step 4 — Configure Groq (optional)

1. Go to https://console.groq.com.
2. Create an API key.
3. AI is optional. The TSR register and numbering work without it.

## Step 5 — Upload to GitHub

1. Sign in at https://github.com.
2. Create a new repository, for example `pia-tsr-tracker`.
3. Upload `app.py`, `requirements.txt`, `README.md`, the `database` folder and `.streamlit/secrets.toml.example`.
4. Do not upload real secrets or API keys.

## Step 6 — Deploy on Streamlit Community Cloud

1. Go to https://share.streamlit.io and sign in with GitHub.
2. Select **Create app**.
3. Choose your repository and branch `main`.
4. Set the main file path to `app.py`.
5. Open Advanced settings → Secrets.
6. Paste the following, replacing the placeholder values:

```toml
SUPABASE_URL = "https://YOUR-PROJECT.supabase.co"
SUPABASE_ANON_KEY = "YOUR_SUPABASE_ANON_KEY"
SUPABASE_SERVICE_ROLE_KEY = "YOUR_SUPABASE_SERVICE_ROLE_KEY"
GROQ_API_KEY = "YOUR_GROQ_API_KEY"
```

7. Click Deploy.

## Step 7 — First login

Sign in using the email/password created in Supabase Authentication and the matching row in `profiles`.

The first administrator must be created manually in Supabase. Do not enable public registration.

## Compliance calculation rules in this MVP

- The day after issue date is Day 1.
- Normal (07 Days): seven calendar days, including weekends.
- Other: user-entered calendar days.
- Urgent (72 Hrs): 72 elapsed hours from 00:00 on the day after issue date.
- Immediate: displays Prior to Next Flight and does not create an artificial date.

Example: Issue date 19-Jan-2026, Other 10 days → Day 1 is 20-Jan-2026 → cut-off is 29-Jan-2026.

## Known MVP limitations / recommended next development

- Add attachment upload using a private Supabase Storage bucket and access controls.
- Add email reminders only after the office approves the notification method.
- Add a dedicated edit screen and immutable version history for record corrections.
- Add PDF export and configurable organization logo/header.
- Add stronger admin/user-management screens.
- Review database access policies and hosting with PIA IT/security before production.
- Review the exact interpretation of 72-hour deadlines with the responsible engineering authority.

## Local run (optional)

Install Python 3.11 or 3.12, then:

```bash
pip install -r requirements.txt
streamlit run app.py
```

Create `.streamlit/secrets.toml` locally with the same TOML settings used in Streamlit Cloud. Never commit that file to GitHub.
