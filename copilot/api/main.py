"""The API: the only door between the app and the database.

Run:  uvicorn copilot.api.main:app --port 8000
Every route except /login and /health needs a login token. Nothing here sends a reply to a customer:
"approve" only saves the text that a person agreed to.
"""
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from copilot.api import queries
from copilot.api.database import audit, change, first, get_db, open_db, rows, save_error
from copilot.api.security import app_secret, current_user, log_in, manager_only
from copilot.ai.taxonomy import TOPICS
from copilot.rag.draft import make_draft
from copilot.rag.search import build_index

Topic = Literal[tuple(TOPICS)]
Urgency = Literal["low", "medium", "high"]


@asynccontextmanager
async def startup(app: FastAPI):
    app_secret()  # stops here with a clear message if the secret is missing or too short
    build_index()  # takes a few seconds, so do it now and not when the first person asks for a draft
    yield


app = FastAPI(title="Customer Complaint Copilot", lifespan=startup)


@app.exception_handler(Exception)
def unexpected(request: Request, error: Exception):
    """Keep the details in app_error. The user only learns that something went wrong."""
    route = request.scope.get("route")
    save_error(f"{request.method} {getattr(route, 'path', 'unknown')}", error)
    return JSONResponse({"detail": "Something went wrong on our side. It has been noted."}, 500)


@app.exception_handler(RequestValidationError)
def bad_input(request: Request, error: RequestValidationError):
    """Name the wrong fields, but never repeat what was typed (it could be a password)."""
    fields = sorted({str(problem["loc"][-1]) for problem in error.errors()})
    return JSONResponse({"detail": f"Please check: {', '.join(fields)}."}, 422)


@app.get("/health")
def health():
    try:
        connection = open_db()
        try:
            first(connection, "SELECT 1")
        finally:
            connection.close()
    except Exception:
        return JSONResponse({"status": "MySQL is not reachable"}, 503)
    return {"status": "ok"}


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


@app.post("/login")
def login(body: Login, db=Depends(get_db)):
    return log_in(db, body.username, body.password)


@app.get("/choices")
def choices(user=Depends(current_user), db=Depends(get_db)):
    """The words the app shows in its drop-down lists."""
    products = [row["product"] for row in rows(db, "SELECT DISTINCT product FROM dim_product ORDER BY product")]
    return {"topics": TOPICS, "urgencies": ["high", "medium", "low"], "products": products}


@app.get("/complaints")
def complaints(user=Depends(current_user), db=Depends(get_db),
               status: Literal["open", "no_draft", "pending", "approved", "rejected"] = "open",
               topic: Topic | None = None, urgency: Urgency | None = None,
               product: str | None = Query(None, max_length=100), text: str | None = Query(None, max_length=100),
               page: int = Query(1, ge=1, le=100_000), page_size: int = Query(10, ge=1, le=100)):
    return queries.find_complaints(db, status, topic, urgency, product, text, page, page_size)


def need_complaint(db, complaint_id: int) -> None:
    if not first(db, "SELECT 1 FROM complaint_text WHERE complaint_id = %s", (complaint_id,)):
        raise HTTPException(404, "This complaint does not exist.")


@app.get("/complaints/{complaint_id}")
def complaint(complaint_id: int, user=Depends(current_user), db=Depends(get_db)):
    found = queries.get_complaint(db, complaint_id)
    if not found:
        raise HTTPException(404, "This complaint does not exist.")
    return found


class NewDraft(BaseModel):
    provider: Literal["baseline", "ollama", "claude"] = "baseline"


@app.post("/complaints/{complaint_id}/drafts", status_code=201)
def create_draft(complaint_id: int, body: NewDraft, user=Depends(current_user), db=Depends(get_db)):
    need_complaint(db, complaint_id)
    # A named lock: if two people press the button together, only one draft is made.
    # MySQL drops the lock by itself when this request closes its connection.
    if not first(db, "SELECT GET_LOCK(CONCAT('copilot-draft-', %s), 0) AS got", (complaint_id,))["got"]:
        raise HTTPException(409, "Someone else is making a draft for this complaint right now.")
    db.rollback()  # start a fresh read, so a draft saved a moment ago is seen
    newest = first(db, "SELECT status FROM reply_draft WHERE complaint_id = %s ORDER BY draft_id DESC LIMIT 1",
                   (complaint_id,))
    if newest and newest["status"] != "rejected":
        raise HTTPException(409, f"This complaint already has a draft that is {newest['status']}.")
    draft_id = make_draft(db, complaint_id, body.provider)
    audit(db, user["username"], "draft_created", complaint_id, draft_id, f"asked for {body.provider}")
    db.commit()
    return {"draft_id": draft_id}


def decide(db, user: dict, draft_id: int, status: str, text: str | None, note: str | None, detail: str) -> dict:
    """Save a decision, but only if nobody has decided yet. MySQL lets just one of two people win."""
    changed = change(db, "UPDATE reply_draft SET status = %s, final_text = %s, review_note = %s, reviewed_by = %s, "
                         "reviewed_at = NOW() WHERE draft_id = %s AND status = 'pending'",
                     (status, text, note, user["username"], draft_id))
    if not changed:
        raise HTTPException(409, "Someone has already decided on this draft. Open it again to see the result.")
    draft = need_draft(db, draft_id)
    audit(db, user["username"], f"draft_{status}", draft["complaint_id"], draft_id, detail)
    db.commit()
    return {"draft_id": draft_id, "status": status}


def need_draft(db, draft_id: int) -> dict:
    draft = first(db, "SELECT complaint_id, draft_text FROM reply_draft WHERE draft_id = %s", (draft_id,))
    if not draft:
        raise HTTPException(404, "This draft does not exist.")
    return draft


class Approve(BaseModel):
    text: str | None = Field(None, max_length=5000)  # None = approve the draft as it is
    accept_warnings: bool = False


@app.post("/drafts/{draft_id}/approve")
def approve(draft_id: int, body: Approve, user=Depends(current_user), db=Depends(get_db)):
    """Save the final text. Nothing is sent. Risky words added by a person need a second, clear yes."""
    draft = need_draft(db, draft_id)
    text = draft["draft_text"] if body.text is None else body.text.strip()
    if not text:
        raise HTTPException(422, "The reply is empty.")
    edited = text != draft["draft_text"]
    warnings = queries.check_edit(text) if edited else []
    if warnings and not body.accept_warnings:
        raise HTTPException(422, {"message": "Please check your edit.", "warnings": warnings})
    detail = "after an edit" if edited else "as written"
    if warnings:
        detail += f"; accepted warnings: {', '.join(warnings)}"
    return decide(db, user, draft_id, "approved", text, None, detail)


class Reject(BaseModel):
    note: str = Field(min_length=1, max_length=500)


@app.post("/drafts/{draft_id}/reject")
def reject(draft_id: int, body: Reject, user=Depends(current_user), db=Depends(get_db)):
    if not body.note.strip():
        raise HTTPException(422, "Please write why the draft is rejected.")
    need_draft(db, draft_id)
    return decide(db, user, draft_id, "rejected", None, body.note.strip(), "")


@app.get("/labeling")
def labeling(number: int | None = Query(None, ge=1),
             user=Depends(current_user), db=Depends(get_db)):
    """One complaint from the 200 to label by hand. The AI label is left out, so it cannot sway anyone."""
    chosen = queries.label_set(db, user["username"])
    done = sum(item["my_label"] is not None for item in chosen)
    if not chosen:
        raise HTTPException(404, "There are no complaints to label yet.")
    if number is None:  # the first one without a label, or the last one when all are done
        number = next((n for n, item in enumerate(chosen, 1) if not item["my_label"]), len(chosen))
    if number > len(chosen):
        raise HTTPException(404, "There is no complaint with this number.")
    item = chosen[number - 1]
    text = first(db, "SELECT narrative FROM complaint_text WHERE complaint_id = %s", (item["complaint_id"],))
    return {**item, **text, "number": number, "done": done, "total": len(chosen)}


class HumanLabel(BaseModel):
    topic: Topic
    urgency: Urgency


@app.put("/labels/{complaint_id}")
def save_label(complaint_id: int, body: HumanLabel, user=Depends(current_user), db=Depends(get_db)):
    if complaint_id not in {item["complaint_id"] for item in queries.label_set(db, user["username"])}:
        raise HTTPException(404, "This complaint is not one of the complaints to label.")
    change(db, "INSERT INTO human_label (complaint_id, labeled_by, topic, urgency) VALUES (%s, %s, %s, %s) AS new "
               "ON DUPLICATE KEY UPDATE topic = new.topic, urgency = new.urgency, labeled_at = NOW()",
           (complaint_id, user["username"], body.topic, body.urgency))
    audit(db, user["username"], "labeled", complaint_id, detail=f"{body.topic}, {body.urgency}")
    db.commit()
    return {"complaint_id": complaint_id}


@app.get("/spikes")
def spikes(user=Depends(current_user), db=Depends(get_db)):
    return rows(db, "SELECT * FROM spike_alert ORDER BY alert_date DESC, z_score DESC LIMIT 50")


@app.get("/metrics")
def metrics(user=Depends(manager_only), db=Depends(get_db)):
    numbers = queries.get_metrics(db)
    try:
        from copilot.monitor import summary
        numbers["system"] = summary(db)
        for problem in numbers["system"].get("recent_errors", []):
            problem.pop("detail", None)  # the full text stays in MySQL
    except Exception as error:  # the rest of the page is still useful without this part
        save_error("GET /metrics summary", error)
        numbers["system"] = None
    return numbers
