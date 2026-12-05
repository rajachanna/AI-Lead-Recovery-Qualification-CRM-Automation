"""Local-first lead inbox, deterministic qualification and consent-first follow-up queue.

No outbound emails, SMS, WhatsApp messages, appointments, or CRM writes.
Follow-ups are drafts for a human, not sent or automatically executed.
"""
import datetime as dt
import json
import re
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path

class Invalid(ValueError): pass
class Missing(LookupError): pass
class Conflict(ValueError): pass

STAGES=("new","contacted","qualified","booked","won","lost")
URGENCY=("today","this_week","this_month","researching")
CHANNELS=("email","sms")
def utcnow():return dt.datetime.now(dt.timezone.utc)
def stamp(value=None):return (value or utcnow()).isoformat(timespec="seconds")
def uid():return uuid.uuid4().hex
def clean(value,name,limit=160,required=False):
    if not isinstance(value,str):raise Invalid(f"{name} must be text")
    text=value.strip()
    if len(text)>limit or (required and not text):raise Invalid(f"{name} must be 1-{limit} characters")
    return text
def contact(email,phone):
    email=clean(email,"email",180).lower();phone=clean(phone,"phone",40)
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email):raise Invalid("Invalid email address")
    normalized_phone=re.sub(r"[\s().-]","",phone)
    if phone and not re.fullmatch(r"\+?[0-9]{8,15}",normalized_phone):raise Invalid("Invalid phone number")
    if not email and not phone:raise Invalid("At least an email or phone number is required")
    return email,normalized_phone
def score_lead(data):
    """Published rule-based rubric; *not* an AI prediction or sales guarantee."""
    score=8;reasons=[]
    urgency=data["urgency"]
    urgency_points={"today":35,"this_week":26,"this_month":14,"researching":4}
    score+=urgency_points[urgency];reasons.append("Urgency: "+urgency.replace("_"," "))
    budget=data["budget"]
    if budget>=5000:score+=27;reasons.append("High stated budget")
    elif budget>=1500:score+=20;reasons.append("Mid stated budget")
    elif budget>=500:score+=12;reasons.append("Stated project budget")
    if data["service"]:score+=10;reasons.append("Service specified")
    if len(data["message"])>=40:score+=9;reasons.append("Detailed inquiry")
    if data["email"] and data["phone"]:score+=8;reasons.append("Multiple contact methods")
    if data["source"] in {"website","referral"}:score+=4;reasons.append("Direct/referral inquiry")
    score=min(score,100)
    return score, "hot" if score>=70 else "warm" if score>=40 else "cold", reasons
def normalized(data):
    if not isinstance(data,dict):raise Invalid("Lead must be an object")
    name=clean(data.get("name",""),"name",120,True)
    email,phone=contact(data.get("email",""),data.get("phone",""))
    service=clean(data.get("service",""),"service",120)
    message=clean(data.get("message",""),"message",2000)
    source=clean(data.get("source","website"),"source",40,True).lower()
    if source not in {"website","referral","facebook","instagram","whatsapp","missed_call","manual","other"}:
        raise Invalid("Unknown lead source")
    urgency=clean(data.get("urgency","researching"),"urgency",20).lower()
    if urgency not in URGENCY:raise Invalid("Unknown urgency")
    value=data.get("budget",0)
    if type(value) not in (int,float) or not 0<=value<=10000000 or value!=value:
        raise Invalid("Budget must be a nonnegative number up to 10 million")
    for flag in ("consent_email","consent_sms"):
        if type(data.get(flag,False)) is not bool:raise Invalid(flag+" must be true or false")
    return {"name":name,"email":email,"phone":phone,"source":source,"service":service,
            "message":message,"urgency":urgency,"budget":int(value),
            "consent_email":bool(data.get("consent_email",False)),
            "consent_sms":bool(data.get("consent_sms",False))}
class LeadStore:
    def __init__(self,path):
        self.path=str(path);Path(self.path).parent.mkdir(parents=True,exist_ok=True)
        with self.conn() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript("""
            CREATE TABLE IF NOT EXISTS leads(
              id TEXT PRIMARY KEY,name TEXT NOT NULL,email TEXT NOT NULL,phone TEXT NOT NULL,
              source TEXT NOT NULL,service TEXT NOT NULL,message TEXT NOT NULL,
              urgency TEXT NOT NULL,budget INTEGER NOT NULL,consent_email INTEGER NOT NULL,
              consent_sms INTEGER NOT NULL,opted_out INTEGER NOT NULL DEFAULT 0,
              stage TEXT NOT NULL,score INTEGER NOT NULL,priority TEXT NOT NULL,
              reasons_json TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS lead_email_unique ON leads(email) WHERE email!='';
            CREATE UNIQUE INDEX IF NOT EXISTS lead_phone_unique ON leads(phone) WHERE phone!='';
            CREATE TABLE IF NOT EXISTS followups(
              id TEXT PRIMARY KEY,lead_id TEXT NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
              step INTEGER NOT NULL,channel TEXT NOT NULL,due_at TEXT NOT NULL,
              subject TEXT NOT NULL,draft TEXT NOT NULL,status TEXT NOT NULL,
              created_at TEXT NOT NULL,completed_at TEXT,
              UNIQUE(lead_id,step,channel)
            );
            CREATE INDEX IF NOT EXISTS followups_due ON followups(status,due_at);
            CREATE TABLE IF NOT EXISTS appointments(
              id TEXT PRIMARY KEY,lead_id TEXT NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
              requested_at TEXT NOT NULL,note TEXT NOT NULL,
              status TEXT NOT NULL,created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS events(
              id TEXT PRIMARY KEY,occurred_at TEXT NOT NULL,action TEXT NOT NULL,
              lead_id TEXT,details TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS webhook_receipts(
              event_id TEXT PRIMARY KEY,lead_id TEXT NOT NULL,received_at TEXT NOT NULL
            );
            """)
    @contextmanager
    def conn(self):
        c=sqlite3.connect(self.path,timeout=15,check_same_thread=False)
        c.row_factory=sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON");c.execute("PRAGMA busy_timeout=15000")
        try:
            with c:yield c
        finally:c.close()
    def event(self,c,action,lead_id,detail):
        c.execute("INSERT INTO events VALUES(?,?,?,?,?)",(uid(),stamp(),action,lead_id,str(detail)[:400]))
    @staticmethod
    def lead_view(row):
        d=dict(row);d["reasons"]=json.loads(d.pop("reasons_json"))
        for f in ("consent_email","consent_sms","opted_out"):d[f]=bool(d[f])
        return d
    def create_lead(self,data,event_id=None):
        d=normalized(data)
        score,priority,reasons=score_lead(d)
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            if event_id:
                prev=c.execute("SELECT lead_id FROM webhook_receipts WHERE event_id=?",(event_id,)).fetchone()
                if prev:
                    row=c.execute("SELECT * FROM leads WHERE id=?",(prev["lead_id"],)).fetchone()
                    return {"lead":self.lead_view(row),"duplicate":True,"reason":"webhook_replay"}
            prev=c.execute("SELECT * FROM leads WHERE (?!='' AND email=?) OR (?!='' AND phone=?) ORDER BY created_at LIMIT 1",
                           (d["email"],d["email"],d["phone"],d["phone"])).fetchone()
            if prev:
                if event_id:c.execute("INSERT INTO webhook_receipts VALUES(?,?,?)",(event_id,prev["id"],stamp()))
                self.event(c,"duplicate_detected",prev["id"],"Existing email or phone. No duplicate created.")
                return {"lead":self.lead_view(prev),"duplicate":True,"reason":"contact_match"}
            lead_id=uid();at=stamp()
            c.execute("""INSERT INTO leads(
            id,name,email,phone,source,service,message,urgency,budget,
            consent_email,consent_sms,stage,score,priority,reasons_json,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (lead_id,d["name"],d["email"],d["phone"],d["source"],d["service"],d["message"],
            d["urgency"],d["budget"],int(d["consent_email"]),int(d["consent_sms"]),"new",
            score,priority,json.dumps(reasons),at,at))
            if event_id:c.execute("INSERT INTO webhook_receipts VALUES(?,?,?)",(event_id,lead_id,at))
            self.event(c,"lead_captured",lead_id,f"Source={d['source']}; priority={priority}; score={score}")
        return {"lead":self.get_lead(lead_id),"duplicate":False}
    def get_lead(self,lead_id):
        with self.conn() as c:row=c.execute("SELECT * FROM leads WHERE id=?",(lead_id,)).fetchone()
        if not row:raise Missing("Lead not found")
        return self.lead_view(row)
    def leads(self):
        with self.conn() as c:rows=c.execute("SELECT * FROM leads ORDER BY created_at DESC,id DESC LIMIT 1000").fetchall()
        return [self.lead_view(r) for r in rows]
    def stage(self,lead_id,new_stage):
        if new_stage not in STAGES:raise Invalid("Invalid pipeline stage")
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT * FROM leads WHERE id=?",(lead_id,)).fetchone()
            if not row:raise Missing("Lead not found")
            if row["stage"]!=new_stage:
                c.execute("UPDATE leads SET stage=?,updated_at=? WHERE id=?",(new_stage,stamp(),lead_id))
                if new_stage in ("booked","won","lost"):
                    c.execute("UPDATE followups SET status='canceled' WHERE lead_id=? AND status='scheduled'",(lead_id,))
                self.event(c,"stage_changed",lead_id,f"{row['stage']} → {new_stage}")
        return self.get_lead(lead_id)
    def opt_out(self,lead_id):
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT * FROM leads WHERE id=?",(lead_id,)).fetchone()
            if not row:raise Missing("Lead not found")
            c.execute("UPDATE leads SET opted_out=1,consent_sms=0,consent_email=0,updated_at=? WHERE id=?",(stamp(),lead_id))
            c.execute("UPDATE followups SET status='canceled' WHERE lead_id=? AND status='scheduled'",(lead_id,))
            self.event(c,"lead_opted_out",lead_id,"All draft reminders canceled")
        return self.get_lead(lead_id)
    def schedule(self,lead_id,channel="email"):
        if channel not in CHANNELS:raise Invalid("Channel must be email or sms")
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT * FROM leads WHERE id=?",(lead_id,)).fetchone()
            if not row:raise Missing("Lead not found")
            if row["opted_out"] or not row["consent_"+channel] or not row[channel if channel=="email" else "phone"]:
                raise Conflict("Consent and a valid contact method are required")
            if row["stage"] in ("booked","won","lost"):raise Conflict("This lead is no longer eligible for follow-up")
            prior=c.execute("SELECT COUNT(*) FROM followups WHERE lead_id=?",(lead_id,)).fetchone()[0]
            if prior:raise Conflict("A follow-up sequence already exists for this lead")
            base=utcnow()
            sequences=[(1,15,"Thanks for reaching out"),(2,24*60,"Checking in on your inquiry"),(3,72*60,"Any questions before we close your inquiry?")]
            created=[]
            for step,minutes,subject in sequences:
                due=stamp(base+dt.timedelta(minutes=minutes))
                text=f"Hi {row['name']}, thanks for asking about {row['service'] or 'our services'}. Would you like a quick consultation? Reply whenever convenient."
                fid=uid()
                c.execute("INSERT INTO followups VALUES(?,?,?,?,?,?,?,?,?,?)",
                          (fid,lead_id,step,channel,due,subject,text,"scheduled",stamp(),None))
                created.append(fid)
            self.event(c,"followups_drafted",lead_id,f"3 {channel} drafts created. No messages sent.")
        return [x for x in self.followups() if x["id"] in created]
    def followups(self):
        with self.conn() as c:
            rows=c.execute("""SELECT f.*,l.name,l.priority,l.email,l.phone
             FROM followups f JOIN leads l ON l.id=f.lead_id
             ORDER BY f.due_at,f.step LIMIT 1500""").fetchall()
        return [dict(r) for r in rows]
    def complete(self,followup_id):
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT * FROM followups WHERE id=?",(followup_id,)).fetchone()
            if not row:raise Missing("Follow-up not found")
            if row["status"]!="scheduled":raise Conflict("Draft is already completed or canceled")
            c.execute("UPDATE followups SET status='completed',completed_at=? WHERE id=?",(stamp(),followup_id))
            self.event(c,"followup_marked_complete",row["lead_id"],
                       f"Step {row['step']} marked complete manually; external delivery not verified")
        return next(x for x in self.followups() if x["id"]==followup_id)
    def appointment(self,lead_id,requested_at,note=""):
        note=clean(note,"appointment note",500)
        try:
            moment=dt.datetime.fromisoformat(requested_at.replace("Z","+00:00"))
            if moment.tzinfo is None:raise ValueError
            if not utcnow()<moment.astimezone(dt.timezone.utc)<utcnow()+dt.timedelta(days=365):raise ValueError
        except (TypeError,AttributeError,ValueError) as exc:raise Invalid("Provide an offset-aware future date within 365 days") from exc
        self.get_lead(lead_id)
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            aid=uid()
            c.execute("INSERT INTO appointments VALUES(?,?,?,?,?,?)",
                      (aid,lead_id,moment.isoformat(),note,"requested",stamp()))
            self.event(c,"appointment_requested",lead_id,
                       "Request recorded only; no external calendar confirmation or notification")
        return next(x for x in self.appointments() if x["id"]==aid)
    def appointments(self):
        with self.conn() as c:
            rows=c.execute("""SELECT a.*,l.name,l.email,l.service
            FROM appointments a JOIN leads l ON l.id=a.lead_id ORDER BY a.requested_at""").fetchall()
        return [dict(r) for r in rows]
    def events(self):
        with self.conn() as c:rows=c.execute("SELECT * FROM events ORDER BY occurred_at DESC,id DESC LIMIT 400").fetchall()
        return [dict(r) for r in rows]
    def metrics(self):
        leads=self.leads();stages={k:sum(x["stage"]==k for x in leads) for k in STAGES}
        queued=self.followups()
        return {"leads":len(leads),"hot":sum(x["priority"]=="hot" for x in leads),
          "warm":sum(x["priority"]=="warm" for x in leads),"cold":sum(x["priority"]=="cold" for x in leads),
          "qualified":sum(x["stage"] in ("qualified","booked","won") for x in leads),
          "open":sum(x["stage"] not in ("won","lost") for x in leads),
          "followup_drafts":sum(x["status"]=="scheduled" for x in queued),
          "followup_completed_manual":sum(x["status"]=="completed" for x in queued),
          "appointments_requested":len(self.appointments()),"stages":stages,
          "messages_sent":0,"bookings_confirmed_externally":0,"live_crm_connected":False}
