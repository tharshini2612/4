"""
Central config / feature toggles for the AI layer.
Flip these switches for a fast offline demo vs a full ML-powered run.
"""

# ---- ML toggle -------------------------------------------------------
# True  -> try to load DistilBERT / Sentence-Transformers (needs internet
#          on first run to download weights, and torch/transformers installed)
# False -> use fast, fully offline keyword/lexicon logic
# NOTE: even when True, every AI module below wraps model calls in a
# try/except and silently falls back to the offline logic, so a flaky
# wifi / missing package never crashes a live demo.
USE_ML_MODELS = False

# ---- OTP delivery ------------------------------------------------------
# "console" -> OTP is only printed to the server console + echoed back in
#              the API response (dev_otp field) so judges can see it live
#              without needing a real inbox. Zero cost, zero setup.
# "smtp"    -> a real email is sent via Gmail/SMTP (needs SMTP_* env vars).
#              Falls back to "console" automatically if not configured or
#              if sending fails, so the demo never breaks.
OTP_DELIVERY_MODE = "console"   # "console" | "smtp"

# Show the OTP in the API JSON response (great for hackathon demos,
# turn OFF before any real deployment).
DEMO_SHOW_OTP_IN_RESPONSE = True

OTP_LENGTH = 6
OTP_EXPIRY_MINUTES = 5
VERIFY_TOKEN_EXPIRY_MINUTES = 15

# SMTP settings (only used if OTP_DELIVERY_MODE == "smtp").
# Set these as environment variables, never hardcode real credentials.
import os
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
SMTP_FROM_NAME = "CivicSense AI"

# ---- SMS OTP slot (future) --------------------------------------------
# Twilio (or any SMS gateway) is NOT free, so it isn't wired in by
# default. See AI/notifier.py -> send_sms_otp() for the exact 6-line
# snippet to drop in once you have a Twilio trial account / SID / token.
SMS_PROVIDER = "none"   # "none" | "twilio"

# ---- Category / Department / SLA map -----------------------------------
# SLA hours = how long a department has before a complaint is considered
# "overdue" and gets auto-escalated (novelty feature: SLA countdown +
# auto priority-bump).
CATEGORY_MAP = {
    "Water Supply":        {"department": "Water Works Dept.",        "sla_hours": 48, "base_weight": 3},
    "Electricity":         {"department": "Electricity Board",        "sla_hours": 24, "base_weight": 3},
    "Roads & Potholes":    {"department": "Public Works Dept.",       "sla_hours": 72, "base_weight": 2},
    "Garbage & Sanitation":{"department": "Sanitation Dept.",         "sla_hours": 24, "base_weight": 2},
    "Public Safety":       {"department": "Police / Safety Cell",     "sla_hours": 12, "base_weight": 4},
    "Noise Pollution":     {"department": "Environment Dept.",       "sla_hours": 48, "base_weight": 1},
    "Other":               {"department": "General Administration",  "sla_hours": 72, "base_weight": 1},
}

PRIORITY_LEVELS = ["Low", "Medium", "High", "Critical"]

# Crowd-verification: every N unique upvotes bumps priority one level
UPVOTE_ESCALATION_STEP = 3
