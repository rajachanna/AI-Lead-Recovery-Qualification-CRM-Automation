"""LeadRescue local API. Signed inbound webhook is fail-closed when unconfigured."""
import hashlib
import hmac
import json
import os
import re
import time
from pathlib import Path

from fastapi import FastAPI,HTTPException,Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field

from .core import LeadStore,Invalid,Missing,Conflict
from .ai import configured,draft

ROOT=Path(__file__).resolve().parents[1]
db=LeadStore(os.getenv("LEADRESCUE_DB",str(ROOT/"data"/"leads.sqlite3")))
app=FastAPI(title="LeadRescue AI",version="0.1.0",docs_url=None,redoc_url=None,openapi_url=None)

@app.middleware("http")
async def security(request,call_next):
    if request.url.path.startswith("/api/") and request.headers.get("content-length"):
        try:
            if int(request.headers["content-length"])>32000:
                return JSONResponse({"detail":"Request is too large"},status_code=413)
        except ValueError:return JSONResponse({"detail":"Invalid Content-Length"},status_code=400)
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Cache-Control"]="no-store"
    if not request.url.path.startswith("/api/"):
        response.headers["Content-Security-Policy"]=(
          "default-src 'self'; style-src 'self'; script-src 'self'; "
          "img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'")
    return response

def handle(fn):
    try:return fn()
    except Invalid as exc:raise HTTPException(422,str(exc)) from exc
    except Missing as exc:raise HTTPException(404,str(exc)) from exc
    except Conflict as exc:raise HTTPException(409,str(exc)) from exc

class LeadIn(BaseModel):
    name:str=Field(min_length=1,max_length=120)
    email:str=Field(default="",max_length=180)
    phone:str=Field(default="",max_length=40)
    source:str="website"
    service:str=Field(default="",max_length=120)
    message:str=Field(default="",max_length=2000)
    urgency:str="researching"
    budget:float=Field(default=0,ge=0,le=10000000)
    consent_email:bool=False
    consent_sms:bool=False
class StageIn(BaseModel):
    stage:str
class FollowupIn(BaseModel):
    channel:str="email"
class AppointmentIn(BaseModel):
    requested_at:str
    note:str=Field(default="",max_length=500)

@app.get("/api/health")
def health():
    return {"ok":True,"app":"LeadRescue AI","mode":"local_reference",
     "score_engine":"transparent_rules","llm_configured":configured(),
     "outbound_messaging_connected":False,"crm_connected":False,
     "calendar_connected":False,"webhook_enabled":bool(os.getenv("LEADRESCUE_WEBHOOK_SECRET"))}
@app.get("/api/metrics")
def metrics():return db.metrics()
@app.get("/api/leads")
def leads():return {"leads":db.leads()}
@app.post("/api/leads")
def create(data:LeadIn):return handle(lambda:db.create_lead(data.model_dump()))
@app.get("/api/leads/{lead_id}")
def lead(lead_id:str):return handle(lambda:db.get_lead(lead_id))
@app.post("/api/leads/{lead_id}/stage")
def stage(lead_id:str,payload:StageIn):return handle(lambda:db.stage(lead_id,payload.stage))
@app.post("/api/leads/{lead_id}/opt-out")
def optout(lead_id:str):return handle(lambda:db.opt_out(lead_id))
@app.get("/api/followups")
def followups():return {"followups":db.followups()}
@app.post("/api/leads/{lead_id}/followups")
def schedule(lead_id:str,payload:FollowupIn):return handle(lambda:{"followups":db.schedule(lead_id,payload.channel)})
@app.post("/api/followups/{followup_id}/complete")
def complete(followup_id:str):return handle(lambda:db.complete(followup_id))
@app.get("/api/appointments")
def appointments():return {"appointments":db.appointments()}
@app.post("/api/leads/{lead_id}/appointments")
def book(lead_id:str,payload:AppointmentIn):
    return handle(lambda:db.appointment(lead_id,payload.requested_at,payload.note))
@app.get("/api/events")
def events():return {"events":db.events()}
@app.post("/api/leads/{lead_id}/ai-draft")
def ai_draft(lead_id:str):
    if not configured():raise HTTPException(503,"LLM is not configured")
    lead=handle(lambda:db.get_lead(lead_id))
    if lead["opted_out"]:raise HTTPException(409,"This contact has opted out")
    if not lead["consent_email"] and not lead["consent_sms"]:
        raise HTTPException(409,"Consent is required before creating an outreach draft")
    try:text=draft(lead)
    except RuntimeError as exc:raise HTTPException(502,str(exc)) from exc
    return {"draft":text,"status":"draft_only","sent":False,"requires_human_review":True}

@app.post("/api/webhooks/lead")
async def inbound(request:Request):
    secret=os.getenv("LEADRESCUE_WEBHOOK_SECRET","")
    if len(secret)<24:raise HTTPException(503,"Webhook endpoint disabled until a 24+ character secret is configured")
    timestamp=request.headers.get("x-leadrescue-timestamp","")
    signature=request.headers.get("x-leadrescue-signature","")
    event_id=request.headers.get("x-leadrescue-event-id","")
    if not re.fullmatch(r"\d{10}",timestamp) or not re.fullmatch(r"[a-f0-9]{64}",signature):
        raise HTTPException(401,"Invalid webhook authentication headers")
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{8,120}",event_id):
        raise HTTPException(400,"Invalid event ID")
    if abs(time.time()-int(timestamp))>300:raise HTTPException(401,"Webhook timestamp expired")
    raw=await request.body()
    if len(raw)>32000:raise HTTPException(413,"Webhook payload too large")
    mac=hmac.new(secret.encode(),timestamp.encode()+b"."+raw,hashlib.sha256).hexdigest()
    if not hmac.compare_digest(mac,signature):raise HTTPException(401,"Invalid webhook signature")
    try:
        obj=json.loads(raw)
        if not isinstance(obj,dict):raise ValueError
        data=LeadIn.model_validate(obj)
    except Exception as exc:raise HTTPException(422,"Webhook lead data invalid") from exc
    return handle(lambda:db.create_lead(data.model_dump(),event_id=event_id))

app.mount("/",StaticFiles(directory=str(ROOT/"web"),html=True),name="web")
