"""
OTP request / verify flow used to confirm a citizen's contact email
before their complaint can be submitted (phone-OTP-equivalent, done via
free email since SMS gateways cost money - see AI/notifier.py for the
Twilio slot to add real phone SMS later).
"""
import hashlib
import random
import secrets
import string
from datetime import datetime, timedelta

from AI.config import OTP_LENGTH, OTP_EXPIRY_MINUTES, VERIFY_TOKEN_EXPIRY_MINUTES, DEMO_SHOW_OTP_IN_RESPONSE
from AI.notifier import send_otp
from backend.database import get_connection

DT_FMT = "%Y-%m-%d %H:%M:%S"


def _hash_otp(otp: str) -> str:
    return hashlib.sha256(otp.encode()).hexdigest()


def request_otp(email: str, purpose: str = "complaint_verification") -> dict:
    otp = "".join(random.choices(string.digits, k=OTP_LENGTH))
    now = datetime.now()
    expires_at = now + timedelta(minutes=OTP_EXPIRY_MINUTES)

    conn = get_connection()
    conn.execute(
        """INSERT INTO otp_requests (target, otp_hash, purpose, expires_at, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (email, _hash_otp(otp), purpose, expires_at.strftime(DT_FMT), now.strftime(DT_FMT)),
    )
    conn.commit()
    conn.close()

    send_otp(email, otp, purpose)

    result = {"message": f"OTP sent to {email}. It expires in {OTP_EXPIRY_MINUTES} minutes."}
    if DEMO_SHOW_OTP_IN_RESPONSE:
        result["dev_otp"] = otp  # hackathon-demo convenience only
    return result


def verify_otp(email: str, otp: str, purpose: str = "complaint_verification") -> dict:
    conn = get_connection()
    row = conn.execute(
        """SELECT * FROM otp_requests WHERE target = ? AND purpose = ? AND verified = 0
           ORDER BY id DESC LIMIT 1""",
        (email, purpose),
    ).fetchone()

    if not row:
        conn.close()
        return {"verified": False, "message": "No pending OTP request for this email."}

    if datetime.now() > datetime.strptime(row["expires_at"], DT_FMT):
        conn.close()
        return {"verified": False, "message": "OTP expired. Please request a new one."}

    if _hash_otp(otp) != row["otp_hash"]:
        conn.close()
        return {"verified": False, "message": "Incorrect OTP."}

    token = secrets.token_hex(20)
    token_expires = (datetime.now() + timedelta(minutes=VERIFY_TOKEN_EXPIRY_MINUTES)).strftime(DT_FMT)
    conn.execute(
        "UPDATE otp_requests SET verified = 1, verify_token = ?, token_expires_at = ? WHERE id = ?",
        (token, token_expires, row["id"]),
    )
    conn.commit()
    conn.close()

    return {"verified": True, "verify_token": token, "message": "Email verified successfully."}


def consume_verify_token(email: str, verify_token: str) -> bool:
    """Checks the token is valid & unexpired for this email; does NOT invalidate
    it (so a resubmission after a validation error doesn't force a fresh OTP)."""
    conn = get_connection()
    row = conn.execute(
        """SELECT * FROM otp_requests WHERE target = ? AND verify_token = ? AND verified = 1
           ORDER BY id DESC LIMIT 1""",
        (email, verify_token),
    ).fetchone()
    conn.close()

    if not row:
        return False
    if datetime.now() > datetime.strptime(row["token_expires_at"], DT_FMT):
        return False
    return True
