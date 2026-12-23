# TC Drone Flight Schools — Tracker

Every day, GitHub opens Transport Canada's drone flight school page in a real browser, reads the full table,
saves it to `docs/schools.json`, and shows what's new on a web page. When new schools appear it also opens a GitHub
issue, which GitHub emails you about (and pushes to the GitHub mobile app).

**Live page:** https://thegongshow.github.io/tcdroneflightschools/

## Features

- **Stats header** — total schools, new in the last 30 days, recently removed, last checked date
- **Map of Canada** — city-level pins (Leaflet + OpenStreetMap, no API key or cost); pins group schools by city
  and update with your filters. Schools without a known city still appear in the list.
- **Search + province/territory filter + sort** (name A–Z or newest first)
- **New in the last 30 days** and **recently removed** sections, with first-seen / removed dates
- **Contact links** — website, email, and phone from the official list, when provided
- Dark, mobile-first design that also works on tablet and desktop

Independent tracker. Not affiliated with, endorsed by, or approved by Transport Canada.
Always confirm details on the [official list](https://tc.canada.ca/en/aviation/drone-safety/drone-pilot-licensing/find-drone-flight-school).

## How it works

- `.github/workflows/check.yml` runs daily (14:00 UTC) and on demand (**Actions → Check drone schools → Run workflow**).
- `scraper/scrape.py` reads Transport Canada's table, merges it into `docs/schools.json`
  (keeping each school's `firstSeen` date), records removals, and refuses to overwrite
  the data if the table looks empty or suspiciously small.
- New schools trigger a GitHub issue, which emails watchers. In the repo, click
  **Watch → Custom → Issues** so you get notified when new schools show up.
- When schools are added **or removed**, the workflow also emails Scott Stren
  (sstren@gmail.com) and Robin Bloch (robin.bloch@westcoastrpas.ca) a detailed
  summary — but only once SMTP secrets are configured (see below). No change,
  no email.

## Email alerts setup (one time)

The alert email is sent by the GitHub Actions workflow itself, not from
anyone's personal mailbox. Add these repository secrets under
**Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Value |
|---|---|
| `SMTP_HOST` | Your mail provider's SMTP host (e.g. `smtp.gmail.com`) |
| `SMTP_PORT` | `587` (STARTTLS) or `465` (SSL) |
| `SMTP_USERNAME` | SMTP login username |
| `SMTP_PASSWORD` | SMTP password / app password |
| `MAIL_FROM` | From address shown on the alert |
| `MAIL_TO` | Optional. Comma-separated recipients; defaults to Scott + Robin |

Free options: a Gmail account with an **App Password** (`smtp.gmail.com`, port
587), or a free transactional tier such as Brevo or Resend (use their SMTP
credentials). Until these secrets exist, the workflow logs a warning and skips
the email — the daily check itself still runs normally.
- GitHub Pages serves the site from the `/docs` folder on `main`
  (**Settings → Pages**: Source = *Deploy from a branch*, Branch = `main`, Folder = `/docs`).

The first run records a baseline, so nothing is flagged as new yet. From the next change on, new schools are flagged.

## Setup (about 10 minutes, no coding)

1. Create a free GitHub account if you don't have one, then click **New repository** (name it `drone-school-tracker`, keep it Public so Pages is free).
2. On the new repo, choose **Add file → Upload files** and drag in everything from this folder, including the hidden `.github` folder (unzip first; on a phone, use a computer for this step). Commit.
3. **Settings → Pages**: Source = *Deploy from a branch*, Branch = `main`, Folder = `/docs`. Save.
4. **Actions** tab: if asked, enable workflows. Open **Check drone schools**, click **Run workflow**. Wait about 2 minutes.
5. Your tracker is at `https://YOUR-USERNAME.github.io/drone-school-tracker/`. On your phone, open it and choose **Add to Home Screen**.
6. In the repo, click **Watch → Custom → Issues** so you get notified when new schools show up.

## If a run fails

GitHub emails you. Open the failed run in **Actions**, download the `debug` file, and send it to whoever helps you with this.
The script refuses to overwrite your data if the table looks empty or suspiciously small.
