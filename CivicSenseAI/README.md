# CivicSense AI

**Smarter Complaint Analysis for Better Governance.**

An AI-powered civic complaint platform: citizens verify their email with an OTP, submit
complaints, AI automatically classifies / prioritizes / routes / de-duplicates them, citizens
track resolution transparently by Complaint ID (with a live SLA countdown and community
upvoting), and authorized admins manage everything from a login-protected dashboard.

## What's new in this build

| Feature | Why it's a differentiator |
|---|---|
| **OTP-verified submissions** | Every complaint on the transparency wall comes from a real, verified email — no bot spam, no throwaway junk. Free (SMTP) today, one function away from real SMS via Twilio. |
| **Auto SLA + escalation engine** | Every complaint gets a category-specific resolution deadline the moment it's filed. Overdue + unresolved → priority is automatically bumped and flagged "Escalated", no cron job required. |
| **Crowd-verified priority** | "I have this issue too" upvotes on the tracking page bump a complaint's *displayed* priority every N verified reports — real community signal, not just one citizen's word. |
| **Smart duplicate bundling** | Semantic similarity + geo-proximity catches "same pothole, different phrasing" reports and links them to the original instead of polluting the queue - and boosts that original's priority. |
| **Public transparency wall + live stats** | Anonymized public feed + Chart.js dashboards (category / status / trend) on the landing page, so the process is visibly accountable, not just to admins. |
| **Ticket-style Complaint ID** | Every ID is presented as a tear-off ticket stub (like a real government counter receipt) — memorable, and matches the "track by ID" mental model exactly. |

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript (vanilla, no build step) |
| Backend | FastAPI (Python) |
| Database | SQLite |
| AI | DistilBERT (sentiment), Sentence-Transformers (semantic classification + duplicate detection), Hugging Face pipeline — every module auto-falls back to offline keyword/lexicon logic |
| Visualization | Chart.js (pie / bar / line) |
| Map | Leaflet.js (OpenStreetMap tiles) |
| OTP delivery | Free SMTP email today; a documented one-function slot to plug in Twilio SMS later |

## Folder Structure

```
CivicSenseAI/
├── frontend/
│   ├── index.html          # Landing page: hero, live stats, transparency wall + map
│   ├── complaint.html      # OTP-gated complaint submission form (map pin + photo)
│   ├── tracking.html       # Track by Complaint ID: timeline, SLA ring, upvote
│   ├── admin.html          # Admin login + dashboard (charts + map + editable table)
│   ├── style.css           # Shared "municipal register" design system
│   └── app.js              # Shared fetch/toast/device-id helpers
├── backend/
│   ├── main.py              # FastAPI app entry point, CORS, static mounts
│   ├── database.py          # SQLite connection + schema
│   ├── models.py             # Pydantic request/response models
│   ├── auth.py                # Admin login (admin / 123) + in-memory bearer session
│   ├── otp.py                 # OTP generate / hash / verify / verify-token issuance
│   └── routes.py              # All API endpoints
├── AI/
│   ├── config.py             # USE_ML_MODELS toggle, OTP mode, SLA hours per category
│   ├── classifier.py         # Category classification + department + priority scoring
│   ├── sentiment.py          # DistilBERT sentiment pipeline (+ lexicon fallback)
│   ├── duplicate.py          # Sentence-Transformers duplicate detection (+ difflib fallback)
│   ├── escalation.py         # SLA deadlines + auto priority-escalation logic
│   └── notifier.py           # OTP delivery: console / SMTP, Twilio slot documented
├── database/                 # complaints.db is created here automatically
├── uploads/                  # uploaded complaint photos are stored here
├── requirements.txt
└── README.md
```

## How to Run (VS Code)

1. **Open the folder** `CivicSenseAI` in VS Code.

2. **Create a virtual environment** (recommended) and activate it:
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS / Linux
   source venv/bin/activate
   ```

3. **Install dependencies** (from the project root, where `requirements.txt` lives):
   ```bash
   pip install -r requirements.txt
   ```
   > The core install is fast and needs nothing paid. PyTorch / Transformers /
   > Sentence-Transformers are commented out in `requirements.txt` - only
   > uncomment + install them if you set `USE_ML_MODELS = True` in `AI/config.py`.

4. **Run the server** (from the project root):
   ```bash
   uvicorn backend.main:app --reload
   ```

5. **Open your browser** at: **http://127.0.0.1:8000**

   - `/` → Landing page (live stats + transparency wall)
   - `/complaint.html` → Verify email via OTP, then submit a complaint
   - `/tracking.html` → Track a complaint by ID, upvote it, watch the SLA ring
   - `/admin.html` → Admin login → dashboard

## OTP Verification (phone-equivalent, done for free)

Real SMS OTP needs a paid gateway (Twilio, MSG91, etc.), so this build verifies the
citizen's **email** instead — same trust guarantee, zero cost. It's controlled by two
switches in `AI/config.py`:

```python
OTP_DELIVERY_MODE = "console"   # "console" | "smtp"
DEMO_SHOW_OTP_IN_RESPONSE = True
```

- **`"console"`** (default): the OTP is printed to the server terminal and echoed back
  in the API response as `dev_otp`, so you (or hackathon judges) can see the whole flow
  work live with zero setup. **Turn `DEMO_SHOW_OTP_IN_RESPONSE` off before any real
  deployment** - that field only exists for demo convenience.
- **`"smtp"`**: sends a real email. Set these environment variables first:
  ```bash
  export SMTP_USER="yourname@gmail.com"
  export SMTP_PASS="your-gmail-app-password"   # not your normal password - use an App Password
  ```
  If sending fails for any reason (no internet, bad creds), it automatically falls back
  to console mode instead of crashing the demo.

**Adding real phone SMS later** takes one function: see the commented Twilio snippet
in `AI/notifier.py::send_sms_otp()` - install `twilio`, drop in your Account SID / Auth
Token / from-number, flip `AI/config.py: SMS_PROVIDER = "twilio"`, done.

## Admin Login

```
User ID:  admin
Password: 123
```

Only after logging in can the dashboard (all complaints, charts, map, status
updates) be viewed - enforced both in the UI and on the backend (every
`/api/admin/*` route requires a valid bearer session token from `/api/admin/login`).

## Complaint Lifecycle

1. Citizen enters their email on `complaint.html` → gets a 6-digit OTP → verifies it →
   the rest of the form unlocks.
2. On submit, the backend instantly:
   - Classifies the **category** and routes to a **department**.
   - Runs **sentiment analysis** and computes a **priority score**.
   - Checks nearby **open complaints in the same category** for a semantic + geo match;
     if found, links this report to the original (crowd-bundling) instead of creating noise.
   - Sets an **SLA deadline** based on the category (e.g. Public Safety = 12h, Roads = 72h).
   - Generates a unique **Complaint ID** (e.g. `CMP-20260822-A1B2C3`) and returns it.
3. The citizen goes to `tracking.html`, enters that ID, and sees: a **Pending → Assigned →
   Resolved** timeline, department, priority (auto-escalated if overdue), a live SLA
   countdown ring, and can tap **"I have this issue too"** to add crowd-verification.
4. Every complaint is also visible (anonymized) on the landing page's **transparency wall**.

## Database Schema

**`complaints`**
```
id, complaint_id, name, phone, email, location, latitude, longitude, complaint, category,
sentiment, sentiment_score, priority, priority_score, department, status, image_path,
remarks, duplicate_of, upvotes, escalated, sla_deadline, created_at, updated_at
```

**`otp_requests`** — one row per OTP send/verify cycle (hashed OTP, verify token, expiry).

**`upvote_log`** — `(complaint_id, device_id)` unique pairs, so the same browser can't
upvote the same complaint twice.

## Deployment notes

- `vercel.json` is included as a starting point for serverless hosting, but note that
  Vercel's filesystem is **ephemeral** - SQLite (`database/complaints.db`) and uploaded
  photos won't persist across deployments/cold starts there. For a real deploy, use a
  host with a persistent disk (Render, Railway, a small VPS) or swap SQLite for a hosted
  Postgres.
- CORS is open (`*`) for ease of local development / demoing.

## Notes

- No hashed passwords / JWT for admin - this is intentionally a simple in-memory
  bearer-token session, appropriate for a hackathon build. Swap in proper auth before
  any real deployment.
- Uploaded complaint photos are stored under `/uploads` and served statically.
- `AI/config.py -> USE_ML_MODELS` toggles real DistilBERT / Sentence-Transformers
  models vs. instant offline keyword logic - every AI module has an automatic fallback
  even when `USE_ML_MODELS = True`, in case a model download fails mid-demo.
