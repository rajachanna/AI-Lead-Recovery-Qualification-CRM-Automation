import datetime as dt
import hashlib
import hmac
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import leadrescue.api as api
from leadrescue.core import LeadStore

class APITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();api.db=LeadStore(Path(self.tmp.name)/"api.sqlite3")
        self.client=TestClient(api.app)
        self.data={"name":"Maya Lee","email":"maya@example.test","phone":"+14155550012",
          "source":"website","service":"HVAC repair","budget":2000,
          "urgency":"this_week","message":"My business needs help with heating repairs.",
          "consent_email":True}
    def tearDown(self):self.client.close();self.tmp.cleanup()
    def create(self):return self.client.post("/api/leads",json=self.data)
    def test_health_and_assets(self):
        for path in ["/","/app.js","/styles.css","/api/health"]:
            self.assertEqual(self.client.get(path).status_code,200)
        h=self.client.get("/api/health").json()
        self.assertFalse(h["outbound_messaging_connected"])
        self.assertFalse(h["crm_connected"])
    def test_api_capture_duplicate_and_metrics(self):
        a=self.create();self.assertEqual(a.status_code,200,a.text)
        self.assertFalse(a.json()["duplicate"])
        self.assertTrue(self.create().json()["duplicate"])
        self.assertEqual(self.client.get("/api/metrics").json()["leads"],1)
    def test_followup_and_stage(self):
        id=self.create().json()["lead"]["id"]
        r=self.client.post(f"/api/leads/{id}/followups",json={"channel":"email"})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(len(r.json()["followups"]),3)
        step=r.json()["followups"][0]["id"]
        self.assertEqual(self.client.post(f"/api/followups/{step}/complete").status_code,200)
        self.assertEqual(self.client.post(f"/api/leads/{id}/stage",json={"stage":"qualified"}).status_code,200)
        self.assertEqual(self.client.get("/api/metrics").json()["messages_sent"],0)
    def test_block_unconsented_sms(self):
        id=self.create().json()["lead"]["id"]
        self.assertEqual(self.client.post(f"/api/leads/{id}/followups",json={"channel":"sms"}).status_code,409)
    def test_optout_blocks_future_drafts(self):
        id=self.create().json()["lead"]["id"]
        self.client.post(f"/api/leads/{id}/opt-out")
        self.assertEqual(self.client.post(f"/api/leads/{id}/followups",json={"channel":"email"}).status_code,409)
    def test_appointment_request(self):
        id=self.create().json()["lead"]["id"]
        when=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=3)).isoformat()
        r=self.client.post(f"/api/leads/{id}/appointments",json={"requested_at":when,"note":"Morning"})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["status"],"requested")
    def test_webhook_disabled_without_secret(self):
        with patch.dict(os.environ,{"LEADRESCUE_WEBHOOK_SECRET":""}):
            self.assertEqual(self.client.post("/api/webhooks/lead",json=self.data).status_code,503)
    def signed(self,secret,timestamp,event_id="evt-00000001",data=None):
        body=json.dumps(data or self.data,separators=(",",":")).encode()
        digest=hmac.new(secret.encode(),str(timestamp).encode()+b"."+body,hashlib.sha256).hexdigest()
        headers={"x-leadrescue-timestamp":str(timestamp),"x-leadrescue-signature":digest,
                 "x-leadrescue-event-id":event_id,"content-type":"application/json"}
        return self.client.post("/api/webhooks/lead",content=body,headers=headers)
    def test_signed_webhook_idempotent(self):
        secret="testing-webhook-secret-strong-phrase"
        with patch.dict(os.environ,{"LEADRESCUE_WEBHOOK_SECRET":secret}):
            ts=int(time.time())
            one=self.signed(secret,ts)
            two=self.signed(secret,ts)
        self.assertEqual(one.status_code,200,one.text)
        self.assertFalse(one.json()["duplicate"])
        self.assertTrue(two.json()["duplicate"])
        self.assertEqual(two.json()["reason"],"webhook_replay")
        self.assertEqual(self.client.get("/api/metrics").json()["leads"],1)
    def test_bad_signature_rejected(self):
        secret="testing-webhook-secret-strong-phrase"
        with patch.dict(os.environ,{"LEADRESCUE_WEBHOOK_SECRET":secret}):
            r=self.signed("wrong-secret-not-equal-expected",int(time.time()))
        self.assertEqual(r.status_code,401)
    def test_expired_timestamp_rejected(self):
        secret="testing-webhook-secret-strong-phrase"
        with patch.dict(os.environ,{"LEADRESCUE_WEBHOOK_SECRET":secret}):
            r=self.signed(secret,int(time.time())-400)
        self.assertEqual(r.status_code,401)
    def test_optional_ai_disabled(self):
        id=self.create().json()["lead"]["id"]
        with patch.dict(os.environ,{"LLM_BASE_URL":"","LLM_API_KEY":"","LLM_MODEL":""}):
            r=self.client.post(f"/api/leads/{id}/ai-draft")
        self.assertEqual(r.status_code,503)
    def test_limit_bad_payload(self):
        self.assertEqual(self.client.post("/api/leads",json={"name":"No email"}).status_code,422)
    def test_event_stream(self):
        self.create()
        self.assertEqual(len(self.client.get("/api/events").json()["events"]),1)
if __name__=="__main__":unittest.main()
