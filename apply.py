from __future__ import annotations

import argparse
import csv
import getpass
import os
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path


ROOT = Path(__file__).parent
CV_PATH = ROOT / "CV_Hasindu_Wanninayake.pdf"
DEFAULT_SENDER = "hasindutwm@gmail.com"
DEFAULT_SUBJECT = "Application for AI Engineer Role – Hasindu Wanninayake"
APPLICATION_LOG = ROOT / "data" / "applications_sent.csv"

MAIL_BODY = """Dear Hiring Team,

I am writing to apply for the AI Engineer position at your organization. As a Full Stack Software Engineer with hands-on production experience building and deploying AI-powered systems, I am confident I can bring immediate and meaningful value to your team.

In my current role at Aahaas, a lifestyle travel super-app, I single-handedly architected and delivered an AI-powered travel itinerary system using LLM models, n8n automation workflows, and MySQL, which is now live at dev.aahaas.com. I also independently built an AI Quotation System (ai.appleholidaysds.com) for a client-facing platform, leveraging large language models, prompt engineering, and automated workflow pipelines to streamline business operations. These are not academic projects. They are live, production-grade AI systems serving real users.

Beyond AI, I bring strong full stack capabilities across Java, the MERN stack (MongoDB, Express, React, Node.js), REST APIs, Spring Boot, and mobile development, allowing me to engineer end-to-end solutions, not just isolated AI components.

I am genuinely excited about the opportunity to contribute to your team's work, and I would welcome the chance to walk you through my projects in an interview at your earliest convenience.

Please find my CV attached for your review.

Thank you for your time and consideration.

Yours sincerely,
Hasindu Wanninayake
AI & Full Stack Software Engineer

Phone: +94 077 939 3662
Email: hasindutwm@gmail.com
LinkedIn: linkedin.com/in/hasindu-wanninayake-1ab155276
Portfolio: https://hasindu-beta.vercel.app/
GitHub: github.com/Iron-voldy
"""


def main() -> None:
    load_local_env(ROOT / ".env.local")
    load_local_env(ROOT / ".env")
    args = parse_args()
    recipient = args.to or input("Company email to apply to: ").strip()
    if not recipient:
        raise SystemExit("Recipient email is required.")
    if "@" not in recipient:
        raise SystemExit(f"Invalid recipient email: {recipient}")
    if not CV_PATH.exists():
        raise SystemExit(f"CV attachment not found: {CV_PATH}")

    sender = args.sender or os.getenv("SMTP_FROM") or os.getenv("SMTP_USER") or DEFAULT_SENDER
    msg = build_message(
        sender=sender,
        recipient=recipient,
        subject=args.subject,
        body=MAIL_BODY,
        attachment=CV_PATH,
    )

    if args.dry_run:
        preview_path = save_preview(msg, recipient)
        print(f"Dry run complete. Email preview saved to: {preview_path}")
        return

    if not args.yes:
        print()
        print(f"To:      {recipient}")
        print(f"From:    {sender}")
        print(f"Subject: {args.subject}")
        print(f"CV:      {CV_PATH}")
        confirm = input("Send this application email now? Type YES to send: ").strip()
        if confirm != "YES":
            print("Cancelled. No email sent.")
            return

    send_message(msg, args)
    log_application(recipient, args.subject, sender)
    print(f"Application email sent to {recipient}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Send Hasindu's AI Engineer application email with CV attached."
    )
    parser.add_argument("to", nargs="?", help="Company/recruiter email address")
    parser.add_argument(
        "--subject",
        default=DEFAULT_SUBJECT,
        help="Email subject line",
    )
    parser.add_argument(
        "--sender",
        default="",
        help="Sender email. Defaults to SMTP_FROM, SMTP_USER, or hasindutwm@gmail.com.",
    )
    parser.add_argument("--smtp-host", default=os.getenv("SMTP_HOST", "smtp.gmail.com"))
    parser.add_argument("--smtp-port", type=int, default=int(os.getenv("SMTP_PORT", "587")))
    parser.add_argument("--smtp-user", default=os.getenv("SMTP_USER", ""))
    parser.add_argument("--smtp-password", default=os.getenv("SMTP_PASSWORD", ""))
    parser.add_argument("--dry-run", action="store_true", help="Save an .eml preview instead of sending")
    parser.add_argument("--yes", action="store_true", help="Skip final confirmation prompt")
    return parser.parse_args()


def load_local_env(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.lstrip("\ufeff").strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def build_message(
    sender: str,
    recipient: str,
    subject: str,
    body: str,
    attachment: Path,
) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)

    with attachment.open("rb") as f:
        msg.add_attachment(
            f.read(),
            maintype="application",
            subtype="pdf",
            filename=attachment.name,
        )
    return msg


def send_message(msg: EmailMessage, args: argparse.Namespace) -> None:
    smtp_user = args.smtp_user or input("SMTP email/login: ").strip()
    smtp_password = args.smtp_password or getpass.getpass("SMTP app password: ")
    if not smtp_user or not smtp_password:
        raise SystemExit("SMTP login and app password are required to send email.")

    context = ssl.create_default_context()
    with smtplib.SMTP(args.smtp_host, args.smtp_port, timeout=30) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()
        server.login(smtp_user, smtp_password)
        server.send_message(msg)


def save_preview(msg: EmailMessage, recipient: str) -> Path:
    out_dir = ROOT / "output" / "email_previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_recipient = recipient.replace("@", "_at_").replace(".", "_")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = out_dir / f"application_{safe_recipient}_{timestamp}.eml"
    path.write_bytes(bytes(msg))
    return path


def log_application(recipient: str, subject: str, sender: str) -> None:
    APPLICATION_LOG.parent.mkdir(parents=True, exist_ok=True)
    exists = APPLICATION_LOG.exists()
    with APPLICATION_LOG.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["sent_at", "recipient", "subject", "sender", "cv"],
        )
        if not exists:
            writer.writeheader()
        writer.writerow(
            {
                "sent_at": datetime.now().isoformat(timespec="seconds"),
                "recipient": recipient,
                "subject": subject,
                "sender": sender,
                "cv": str(CV_PATH),
            }
        )


if __name__ == "__main__":
    main()
