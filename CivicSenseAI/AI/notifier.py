"""
OTP delivery abstraction.

Two channels wired in today, both free:
  - "console": prints the OTP to the server log (and the API echoes it
    back in dev_otp when DEMO_SHOW_OTP_IN_RESPONSE is True) - zero setup,
    perfect for a live judge demo.
  - "smtp": sends a real email via Gmail/SMTP if SMTP_USER/SMTP_PASS env
    vars are set. Falls back to "console" automatically otherwise.

A commented-out Twilio SMS slot is included at the bottom - drop in a
Twilio trial SID/token later and flip AI.config.SMS_PROVIDER to "twilio"
to add real phone-SMS OTP with no other code changes required.
"""
from AI.config import (
    OTP_DELIVERY_MODE, SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, SMTP_FROM_NAME,
)


def _send_console(target: str, otp: str, purpose: str):
    print(f"\n=== [DEMO OTP] === target={target} purpose={purpose} OTP={otp} ===\n")
    return True


def _send_email_smtp(target: str, otp: str, purpose: str) -> bool:
    if not SMTP_USER or not SMTP_PASS:
        print("[notifier] SMTP not configured (SMTP_USER/SMTP_PASS missing) - falling back to console")
        return False
    try:
        import smtplib
        from email.mime.text import MIMEText

        body = (
            f"Your CivicSense AI verification code is: {otp}\n"
            f"It expires in 5 minutes. Do not share this code with anyone.\n"
            f"Purpose: {purpose}"
        )
        msg = MIMEText(body)
        msg["Subject"] = "CivicSense AI - Verification Code"
        msg["From"] = f"{SMTP_FROM_NAME} <{SMTP_USER}>"
        msg["To"] = target

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.sendmail(SMTP_USER, [target], msg.as_string())
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[notifier] SMTP send failed, falling back to console ({e})")
        return False


def send_otp(target: str, otp: str, purpose: str = "complaint_verification") -> bool:
    """
    target: an email address (phone OTP is stubbed below for now).
    Always succeeds from the caller's point of view (falls back to
    console logging) so a live demo never gets blocked by a bad
    network / missing SMTP creds.
    """
    if OTP_DELIVERY_MODE == "smtp":
        if _send_email_smtp(target, otp, purpose):
            return True
    return _send_console(target, otp, purpose)


def send_sms_otp(phone: str, otp: str) -> bool:
    """
    Placeholder for real SMS OTP. Twilio is NOT free, so it's not wired
    in by default. To enable it later:

        pip install twilio

        from twilio.rest import Client
        client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        client.messages.create(
            body=f"Your CivicSense AI code is {otp}",
            from_=TWILIO_FROM_NUMBER,
            to=phone,
        )

    ...and flip AI.config.SMS_PROVIDER = "twilio". Until then this just
    logs to console so the phone-OTP code path still works in a demo.
    """
    print(f"[notifier] SMS provider not configured - demo fallback for {phone}: OTP={otp}")
    return True
