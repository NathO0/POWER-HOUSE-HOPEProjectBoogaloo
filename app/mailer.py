import json
import os
import urllib.request
import threading

def send_email(to_address: str, subject: str, body: str) -> None:
    webhook_url = os.getenv("MAIL_WEBHOOK_URL", "").strip()
    webhook_token = os.getenv("MAIL_WEBHOOK_TOKEN", "").strip()

    if not webhook_url:
        print(f"\n--- EMAIL TO {to_address} ---\nSubject: {subject}\n\n{body}\n-------------------------\n")
        return

    payload = json.dumps({
        "token": webhook_token,
        "to": to_address,
        "subject": subject,
        "body": body,
    }).encode("utf-8")

    req = urllib.request.Request(
        webhook_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        result = json.loads(resp.read().decode("utf-8"))
        if not result.get("ok"):
            raise RuntimeError(f"Apps Script relay error: {result.get('error')}")

def send_email_async(to, subject, body):
    """Send in the background, so the page answers just as fast whether or not an email goes out."""
    def _send():
        try:
            send_email(to, subject, body)
        except Exception as exc:
            print(f"Could not send email to {to}: {exc}")

    threading.Thread(target=_send, daemon=True).start()
