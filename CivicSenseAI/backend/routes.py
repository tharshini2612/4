import os
import random
import string
import shutil
from datetime import datetime

from fastapi import APIRouter, Form, UploadFile, File, HTTPException, Depends, Query

from backend.database import get_connection
from backend.models import OTPRequestIn, OTPVerifyIn, AdminLoginIn, AdminUpdateIn, UpvoteIn
from backend import otp as otp_service
from backend import auth
from AI.classifier import classify_category, compute_priority
from AI.sentiment import analyze_sentiment
from AI.duplicate import find_duplicate
from AI.escalation import sla_deadline, check_escalation

router = APIRouter()

DT_FMT = "%Y-%m-%d %H:%M:%S"
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


def _now_str() -> str:
    return datetime.now().strftime(DT_FMT)


def _generate_complaint_id() -> str:
    date_part = datetime.now().strftime("%Y%m%d")
    rand_part = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"CMP-{date_part}-{rand_part}"


def _row_to_dict(row) -> dict:
    return dict(row)


def _apply_escalation(complaint: dict) -> dict:
    """Recompute live SLA/escalation state for display, and persist a bump
    the first time a complaint is discovered to be overdue."""
    esc = check_escalation(complaint)
    if esc["escalated"] and not complaint.get("escalated"):
        conn = get_connection()
        conn.execute(
            "UPDATE complaints SET priority = ?, escalated = 1, updated_at = ? WHERE complaint_id = ?",
            (esc["persisted_priority"], _now_str(), complaint["complaint_id"]),
        )
        conn.commit()
        conn.close()
    complaint["priority"] = esc["priority"]  # display priority (includes crowd bump)
    complaint["escalated"] = 1 if esc["escalated"] else complaint.get("escalated", 0)
    complaint["sla_seconds_remaining"] = esc["seconds_remaining"]
    complaint["sla_overdue"] = esc["overdue"]
    return complaint


def _public_view(c: dict) -> dict:
    """Anonymized view for the transparency wall / public tracking."""
    return {
        "complaint_id": c["complaint_id"],
        "location": c["location"],
        "latitude": c["latitude"],
        "longitude": c["longitude"],
        "category": c["category"],
        "sentiment": c["sentiment"],
        "priority": c["priority"],
        "department": c["department"],
        "status": c["status"],
        "remarks": c["remarks"],
        "upvotes": c["upvotes"],
        "escalated": bool(c["escalated"]),
        "sla_deadline": c["sla_deadline"],
        "sla_seconds_remaining": c.get("sla_seconds_remaining"),
        "sla_overdue": c.get("sla_overdue"),
        "duplicate_of": c["duplicate_of"],
        "image_path": c["image_path"],
        "created_at": c["created_at"],
        "updated_at": c["updated_at"],
    }


# ------------------------------------------------------------------ OTP ---
@router.post("/api/otp/request")
def otp_request(payload: OTPRequestIn):
    return otp_service.request_otp(payload.email)


@router.post("/api/otp/verify")
def otp_verify(payload: OTPVerifyIn):
    result = otp_service.verify_otp(payload.email, payload.otp)
    if not result["verified"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return result


# ------------------------------------------------------------ Complaints ---
@router.post("/api/complaints")
def submit_complaint(
    name: str = Form(...),
    phone: str = Form(...),
    email: str = Form(...),
    verify_token: str = Form(...),
    location: str = Form(""),
    latitude: float | None = Form(None),
    longitude: float | None = Form(None),
    complaint: str = Form(...),
    file: UploadFile | None = File(None),
):
    if not otp_service.consume_verify_token(email, verify_token):
        raise HTTPException(status_code=401, detail="Email not verified. Please verify OTP first.")

    conn = get_connection()

    # Pull open complaints in the same rough area for duplicate detection
    existing = conn.execute(
        "SELECT complaint_id, complaint, category, latitude, longitude, status FROM complaints"
    ).fetchall()
    existing = [dict(r) for r in existing]

    category = classify_category(complaint)
    sentiment = analyze_sentiment(complaint)

    dup = find_duplicate(complaint, latitude, longitude, category, existing)

    image_path = None
    if file is not None and file.filename:
        ext = os.path.splitext(file.filename)[1]
        safe_name = f"{_generate_complaint_id()}{ext}"
        dest = os.path.join(UPLOAD_DIR, safe_name)
        with open(dest, "wb") as f:
            shutil.copyfileobj(file.file, f)
        image_path = f"/uploads/{safe_name}"

    complaint_id = _generate_complaint_id()
    now = _now_str()

    if dup is not None:
        # Same real-world issue already reported: bundle as an upvote on
        # the original instead of creating priority-diluting noise.
        conn.execute(
            "UPDATE complaints SET upvotes = upvotes + 1, updated_at = ? WHERE complaint_id = ?",
            (now, dup["complaint_id"]),
        )
        priority_info = compute_priority(category, sentiment, upvotes=0)
        deadline = sla_deadline(category, now)
        conn.execute(
            """INSERT INTO complaints (complaint_id, name, phone, email, location, latitude, longitude,
               complaint, category, sentiment, sentiment_score, priority, priority_score, department,
               status, image_path, remarks, duplicate_of, upvotes, escalated, sla_deadline, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (complaint_id, name, phone, email, location, latitude, longitude, complaint,
             category, sentiment["label"], sentiment["score"], priority_info["priority"],
             priority_info["priority_score"], priority_info["department"], "Pending",
             image_path, None, dup["complaint_id"], 0, 0, deadline, now, now),
        )
        conn.commit()
        conn.close()
        return {
            "complaint_id": complaint_id,
            "message": "This looks like an existing reported issue nearby - "
                       "we've linked your report to it and boosted its priority.",
            "linked_to": dup["complaint_id"],
            "category": category,
            "department": priority_info["department"],
        }

    priority_info = compute_priority(category, sentiment, upvotes=0)
    deadline = sla_deadline(category, now)

    conn.execute(
        """INSERT INTO complaints (complaint_id, name, phone, email, location, latitude, longitude,
           complaint, category, sentiment, sentiment_score, priority, priority_score, department,
           status, image_path, remarks, duplicate_of, upvotes, escalated, sla_deadline, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (complaint_id, name, phone, email, location, latitude, longitude, complaint,
         category, sentiment["label"], sentiment["score"], priority_info["priority"],
         priority_info["priority_score"], priority_info["department"], "Pending",
         image_path, None, None, 0, 0, deadline, now, now),
    )
    conn.commit()
    conn.close()

    return {
        "complaint_id": complaint_id,
        "message": "Complaint submitted successfully.",
        "category": category,
        "sentiment": sentiment["label"],
        "priority": priority_info["priority"],
        "department": priority_info["department"],
        "sla_deadline": deadline,
    }


@router.get("/api/complaints/{complaint_id}")
def track_complaint(complaint_id: str):
    conn = get_connection()
    row = conn.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Complaint ID not found")
    c = _apply_escalation(_row_to_dict(row))
    return _public_view(c)


@router.post("/api/complaints/{complaint_id}/upvote")
def upvote_complaint(complaint_id: str, payload: UpvoteIn):
    conn = get_connection()
    row = conn.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Complaint ID not found")

    try:
        conn.execute(
            "INSERT INTO upvote_log (complaint_id, device_id, created_at) VALUES (?, ?, ?)",
            (complaint_id, payload.device_id, _now_str()),
        )
    except Exception:
        conn.close()
        raise HTTPException(status_code=409, detail="You've already verified this complaint.")

    conn.execute(
        "UPDATE complaints SET upvotes = upvotes + 1, updated_at = ? WHERE complaint_id = ?",
        (_now_str(), complaint_id),
    )
    conn.commit()
    new_row = conn.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
    conn.close()
    c = _apply_escalation(_row_to_dict(new_row))
    return {"complaint_id": complaint_id, "upvotes": c["upvotes"], "priority": c["priority"]}


# ------------------------------------------------------------- Public ----
@router.get("/api/public/feed")
def public_feed(
    category: str | None = None,
    status: str | None = None,
    limit: int = Query(20, le=100),
    offset: int = 0,
):
    conn = get_connection()
    query = "SELECT * FROM complaints WHERE 1=1"
    params: list = []
    if category:
        query += " AND category = ?"
        params.append(category)
    if status:
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
    params += [limit, offset]

    rows = conn.execute(query, params).fetchall()
    conn.close()
    items = [_public_view(_apply_escalation(_row_to_dict(r))) for r in rows]
    return {"count": len(items), "items": items}


@router.get("/api/public/stats")
def public_stats():
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
    resolved = conn.execute("SELECT COUNT(*) FROM complaints WHERE status='Resolved'").fetchone()[0]
    pending = conn.execute("SELECT COUNT(*) FROM complaints WHERE status='Pending'").fetchone()[0]
    assigned = conn.execute("SELECT COUNT(*) FROM complaints WHERE status='Assigned'").fetchone()[0]
    escalated = conn.execute("SELECT COUNT(*) FROM complaints WHERE escalated=1").fetchone()[0]

    by_category = conn.execute(
        "SELECT category, COUNT(*) as cnt FROM complaints GROUP BY category"
    ).fetchall()
    by_priority = conn.execute(
        "SELECT priority, COUNT(*) as cnt FROM complaints GROUP BY priority"
    ).fetchall()
    by_day = conn.execute(
        "SELECT substr(created_at,1,10) as day, COUNT(*) as cnt FROM complaints GROUP BY day ORDER BY day"
    ).fetchall()
    avg_resolution = conn.execute(
        """SELECT AVG((julianday(updated_at) - julianday(created_at)) * 24)
           FROM complaints WHERE status='Resolved'"""
    ).fetchone()[0]
    conn.close()

    return {
        "total": total,
        "resolved": resolved,
        "pending": pending,
        "assigned": assigned,
        "escalated": escalated,
        "resolution_rate": round((resolved / total) * 100, 1) if total else 0,
        "avg_resolution_hours": round(avg_resolution, 1) if avg_resolution else None,
        "by_category": {r["category"]: r["cnt"] for r in by_category},
        "by_priority": {r["priority"]: r["cnt"] for r in by_priority},
        "by_day": [{"day": r["day"], "count": r["cnt"]} for r in by_day],
    }


# -------------------------------------------------------------- Admin ----
@router.post("/api/admin/login")
def admin_login(payload: AdminLoginIn):
    token = auth.login(payload.user_id, payload.password)
    return {"token": token, "message": "Login successful"}


@router.get("/api/admin/complaints")
def admin_list_complaints(
    status: str | None = None,
    category: str | None = None,
    priority: str | None = None,
    department: str | None = None,
    search: str | None = None,
    _admin=Depends(auth.require_admin),
):
    conn = get_connection()
    query = "SELECT * FROM complaints WHERE 1=1"
    params: list = []
    for field, val in [("status", status), ("category", category), ("priority", priority), ("department", department)]:
        if val:
            query += f" AND {field} = ?"
            params.append(val)
    if search:
        query += " AND (complaint LIKE ? OR name LIKE ? OR complaint_id LIKE ?)"
        like = f"%{search}%"
        params += [like, like, like]
    query += " ORDER BY created_at DESC"

    rows = conn.execute(query, params).fetchall()
    conn.close()
    items = [_apply_escalation(_row_to_dict(r)) for r in rows]
    # sort so overdue/escalated + highest priority float to the top for the admin
    priority_rank = {"Critical": 3, "High": 2, "Medium": 1, "Low": 0}
    items.sort(key=lambda c: (c["escalated"], priority_rank.get(c["priority"], 0)), reverse=True)
    return {"count": len(items), "items": items}


@router.patch("/api/admin/complaints/{complaint_id}")
def admin_update_complaint(complaint_id: str, payload: AdminUpdateIn, _admin=Depends(auth.require_admin)):
    conn = get_connection()
    row = conn.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Complaint ID not found")

    fields, params = [], []
    for col in ["status", "remarks", "department", "priority"]:
        val = getattr(payload, col)
        if val is not None:
            fields.append(f"{col} = ?")
            params.append(val)
    if not fields:
        conn.close()
        raise HTTPException(status_code=400, detail="No fields to update")

    fields.append("updated_at = ?")
    params.append(_now_str())
    params.append(complaint_id)

    conn.execute(f"UPDATE complaints SET {', '.join(fields)} WHERE complaint_id = ?", params)
    conn.commit()
    new_row = conn.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
    conn.close()
    return _row_to_dict(new_row)


@router.get("/api/admin/analytics")
def admin_analytics(_admin=Depends(auth.require_admin)):
    return public_stats()
