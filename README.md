# VRR Parking - Daily Visitor Registration Automation

Automatically logs into `app.vrrparking.com` and submits a "Create Visitor
Parking" request using Playwright.

---

## Part 1 — Test locally on your Mac

### 1. Install prerequisites
```bash
cd vrr-parking-automation
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

### 2. Add your credentials
```bash
cp .env.example .env
```
Open `.env` and fill in your real email/password. This file is in
`.gitignore`, so it will never be committed to GitHub.

### 3. Fill in your details
Open `config.json` and replace the placeholder values with your real
apartment name/search term, license plate, vehicle, resident, and visitor
info. This file has no secrets in it, so it's fine to commit.

### 4. Run it with a visible browser first (recommended)
```bash
python register_parking.py --headed
```
Watch it log in and fill the form. This lets you catch any field-name
mismatches before running headless.

### 5. Run it normally (headless)
```bash
python register_parking.py
```

Screenshots are saved to `logs/` before submitting and after (and on any
error), so you can always confirm what happened.

### If a field doesn't get filled correctly
VRR Parking's form field names weren't inspectable ahead of time — I built
the selectors from what's visible on screen (labels/placeholders), which is
usually reliable but can occasionally miss if the underlying HTML differs.
If a step fails:
1. Run with `--headed` and watch where it stops.
2. Right-click the problem field in Chrome → Inspect → note its `name`,
   `id`, or `aria-label`.
3. Tell me what you see and I'll adjust the corresponding line in
   `register_parking.py`.

You can also use Playwright's own recorder to generate reliable selectors:
```bash
playwright codegen https://app.vrrparking.com/login
```

---

## Part 2 — Deploy to GitHub with a daily GitHub Action

### 1. Create a GitHub repo and push the code
```bash
git init
git add .
git commit -m "VRR Parking daily registration automation"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```
`.env` will NOT be pushed (it's git-ignored) — your password never touches
GitHub as plain text.

### 2. Add your credentials as GitHub Secrets
In your repo on GitHub: **Settings → Secrets and variables → Actions → New
repository secret**, and add:
- `VRR_EMAIL`
- `VRR_PASSWORD`

### 3. The workflow is already set up
`.github/workflows/daily-register.yml` will:
- Run every day at 07:00 UTC (edit the `cron` line to change the time —
  cron times are always UTC, so convert from your local timezone)
- Install Playwright + Chromium
- Run `register_parking.py` using your GitHub Secrets
- Upload the `logs/` screenshots as a downloadable artifact on every run,
  so you can verify it worked (or debug if it didn't) from the Actions tab

### 4. Test it manually before waiting for the schedule
Go to the **Actions** tab on GitHub → **Daily VRR Parking Registration** →
**Run workflow**. Then check the run's logs and download the
`run-screenshots` artifact to confirm the submission went through.

---

## Notes
- If VRR Parking ever adds a CAPTCHA or 2FA to login, this script will stop
  working at that step — those are intentionally hard to automate around,
  since they exist to block bots. If that happens, let me know what you see
  and we can figure out next steps.
- `config.json` currently repeats the same visitor/vehicle every day. If you
  need different details on different days (e.g., a different guest), just
  edit `config.json` (locally or directly on GitHub) before that day's run.
