"""Email Scott and Robin when the daily checker finds new/removed flight schools.

Run by .github/workflows/check.yml only when scraper/scrape.py wrote
changes.json (i.e. schools were added and/or removed). Sends via SMTP using
GitHub Actions secrets; if the secrets are not set yet it logs a warning and
exits 0 so the checker run never fails because of email setup.

Required secrets (repo Settings -> Secrets and variables -> Actions):
  SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, MAIL_FROM
Optional secret:
  MAIL_TO  (comma-separated; defaults to Scott + Robin below)
"""
import json, os, pathlib, smtplib, ssl, sys
from email.message import EmailMessage

CHANGES = pathlib.Path("changes.json")
APP_URL = "https://thegongshow.github.io/tcdroneflightschools/"
TC_URL = "https://tc.canada.ca/en/aviation/drone-safety/find-drone-flight-school"
DEFAULT_TO = "sstren@gmail.com,robin.bloch@westcoastrpas.ca"


def school_lines(schools, date_label, date_key):
    lines = []
    for s in schools:
        lines.append(f"• {s.get('name', 'Unnamed school')}")
        if s.get("areas"):
            lines.append(f"  Location / area served: {s['areas']}")
        contact = " · ".join(x for x in (s.get("email"), s.get("phone"), s.get("website")) if x)
        if contact:
            lines.append(f"  Contact: {contact}")
        if s.get(date_key):
            lines.append(f"  {date_label}: {s[date_key]}")
        lines.append("")
    return lines


def build_email(changes):
    added = changes.get("added", [])
    removed = changes.get("removed", [])
    date = changes.get("date", "")
    total = changes.get("total", "?")
    subject = (f"Transport Canada Drone Flight Schools — update: "
               f"{len(added)} new, {len(removed)} removed ({date})")
    body = [
        "Hello Scott and Robin,",
        "",
        "The Transport Canada Drone Flight Schools tracker detected a change on "
        "Transport Canada's official flight school list during today's check.",
        "",
        f"Summary ({date})",
        f"• Schools currently listed: {total}",
        f"• New schools: {len(added)}",
        f"• Removed schools: {len(removed)}",
        "",
    ]
    if added:
        body += [f"NEW SCHOOLS ({len(added)})", ""]
        body += school_lines(added, "First seen", "firstSeen")
    if removed:
        body += [f"REMOVED SCHOOLS ({len(removed)})", ""]
        body += school_lines(removed, "Removed", "removedOn")
    body += [
        f"View the live tracker: {APP_URL}",
        f"Official Transport Canada list: {TC_URL}",
        "",
        "This is an automated notification from the Transport Canada Drone "
        "Flight Schools tracker on GitHub. It is sent only when schools are "
        "added to or removed from the official list. The tracker is "
        "independent and is not affiliated with, endorsed by, or approved by "
        "Transport Canada; always confirm details on the official list.",
        "",
        "— Transport Canada Drone Flight Schools tracker (automated)",
    ]
    return subject, "\n".join(body)


def main():
    dry_run = "--dry-run" in sys.argv
    if not CHANGES.exists():
        print("No changes.json — no new or removed schools. No email sent.")
        return 0
    changes = json.loads(CHANGES.read_text(encoding="utf-8"))
    if not changes.get("added") and not changes.get("removed"):
        print("No new or removed schools. No email sent.")
        return 0

    subject, body = build_email(changes)
    to = [a.strip() for a in os.environ.get("MAIL_TO", DEFAULT_TO).split(",") if a.strip()]

    if dry_run:
        print(f"DRY RUN — would send to: {', '.join(to)}")
        print(f"Subject: {subject}\n\n{body}")
        return 0

    host = os.environ.get("SMTP_HOST", "").strip()
    username = os.environ.get("SMTP_USERNAME", "").strip()
    password = os.environ.get("SMTP_PASSWORD", "")
    mail_from = os.environ.get("MAIL_FROM", "").strip() or username
    if not (host and username and password and mail_from):
        print("::warning::Flight-school change detected, but email was NOT sent: "
              "SMTP secrets are not configured. Add SMTP_HOST, SMTP_PORT, "
              "SMTP_USERNAME, SMTP_PASSWORD and MAIL_FROM under repo "
              "Settings -> Secrets and variables -> Actions.")
        return 0
    port = int(os.environ.get("SMTP_PORT", "587") or 587)

    msg = EmailMessage()
    msg["From"] = f"Transport Canada Drone Flight Schools tracker <{mail_from}>"
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
    msg.set_content(body)

    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=context, timeout=30) as server:
            server.login(username, password)
            server.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=30) as server:
            server.starttls(context=context)
            server.login(username, password)
            server.send_message(msg)
    print(f"Alert email sent to {', '.join(to)}: {subject}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
