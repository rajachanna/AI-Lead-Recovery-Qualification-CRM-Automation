import concurrent.futures
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from leadrescue.core import LeadStore,Invalid,Missing,Conflict,normalized,score_lead

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=LeadStore(Path(self.tmp.name)/"leads.sqlite3")
        self.lead={"name":"Amina Khan","email":"amina@example.test","phone":"+14155550001",
            "source":"website","service":"Roof repair","urgency":"today",
            "budget":5500,"message":"Need an urgent roof inspection and repair estimate this week.",
            "consent_email":True,"consent_sms":False}
    def tearDown(self):self.tmp.cleanup()
    def add(self,**changes):return self.db.create_lead({**self.lead,**changes})["lead"]
    def test_validation_missing_contact(self):
        with self.assertRaises(Invalid):self.add(email="",phone="")
    def test_validation_bad_email(self):
        with self.assertRaises(Invalid):self.add(email="not-an-email")
    def test_validation_bad_phone(self):
        with self.assertRaises(Invalid):self.add(phone="123")
    def test_reject_untrusted_source_and_budget(self):
        with self.assertRaises(Invalid):self.add(source="unknown_channel")
        with self.assertRaises(Invalid):self.add(budget=-1)
        with self.assertRaises(Invalid):self.add(consent_email="yes")
    def test_lead_score_is_rule_based_and_explainable(self):
        l=self.add()
        self.assertEqual(l["priority"],"hot")
        self.assertGreaterEqual(l["score"],70)
        self.assertIn("High stated budget",l["reasons"])
        self.assertEqual(l["stage"],"new")
    def test_cold_lead(self):
        l=self.add(urgency="researching",budget=0,service="",message="Hi",phone="",source="other")
        self.assertEqual(l["priority"],"cold")
    def test_duplicate_email_is_case_insensitive(self):
        a=self.add()
        b=self.db.create_lead({**self.lead,"email":"AMINA@EXAMPLE.TEST","phone":""})
        self.assertTrue(b["duplicate"]);self.assertEqual(b["lead"]["id"],a["id"])
        self.assertEqual(self.db.metrics()["leads"],1)
    def test_duplicate_phone(self):
        a=self.add()
        b=self.db.create_lead({**self.lead,"email":"other@example.test"})
        self.assertTrue(b["duplicate"]);self.assertEqual(b["lead"]["id"],a["id"])
    def test_different_contacts_unique(self):
        self.add()
        b=self.add(email="b@example.test",phone="+14155550002")
        self.assertEqual(len(self.db.leads()),2)
        self.assertEqual(b["email"],"b@example.test")
    def test_webhook_event_replay_idempotent(self):
        a=self.db.create_lead(self.lead,event_id="event:0000001")
        b=self.db.create_lead(self.lead,event_id="event:0000001")
        self.assertFalse(a["duplicate"]);self.assertTrue(b["duplicate"])
        self.assertEqual(b["reason"],"webhook_replay")
    def test_followup_requires_consent(self):
        lead=self.add(consent_email=False)
        with self.assertRaises(Conflict):self.db.schedule(lead["id"],"email")
    def test_sms_requires_independent_consent(self):
        lead=self.add()
        with self.assertRaises(Conflict):self.db.schedule(lead["id"],"sms")
    def test_email_requires_email_even_with_consent(self):
        lead=self.add(email="",consent_email=True)
        with self.assertRaises(Conflict):self.db.schedule(lead["id"],"email")
    def test_followup_drafts_not_sent(self):
        lead=self.add()
        tasks=self.db.schedule(lead["id"],"email")
        self.assertEqual(len(tasks),3)
        self.assertEqual({x["status"] for x in tasks},{"scheduled"})
        self.assertEqual([x["step"] for x in tasks],[1,2,3])
        self.assertEqual(self.db.metrics()["messages_sent"],0)
        self.assertTrue(all("Amina" in x["draft"] for x in tasks))
    def test_duplicate_sequence_blocked(self):
        lead=self.add();self.db.schedule(lead["id"])
        with self.assertRaises(Conflict):self.db.schedule(lead["id"])
    def test_followup_complete_is_manual(self):
        lead=self.add();item=self.db.schedule(lead["id"])[0]
        result=self.db.complete(item["id"])
        self.assertEqual(result["status"],"completed")
        self.assertEqual(self.db.metrics()["messages_sent"],0)
        with self.assertRaises(Conflict):self.db.complete(item["id"])
    def test_opt_out_cancels_drafts(self):
        lead=self.add();self.db.schedule(lead["id"])
        result=self.db.opt_out(lead["id"])
        self.assertTrue(result["opted_out"])
        self.assertFalse(result["consent_email"])
        self.assertTrue(all(x["status"]=="canceled" for x in self.db.followups()))
        with self.assertRaises(Conflict):self.db.schedule(lead["id"])
    def test_won_cancels_followups(self):
        lead=self.add();self.db.schedule(lead["id"])
        x=self.db.stage(lead["id"],"won")
        self.assertEqual(x["stage"],"won")
        self.assertTrue(all(y["status"]=="canceled" for y in self.db.followups()))
    def test_invalid_stage(self):
        l=self.add()
        with self.assertRaises(Invalid):self.db.stage(l["id"],"notreal")
    def test_appointment_is_request_not_booking(self):
        lead=self.add()
        when=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=2)).isoformat()
        item=self.db.appointment(lead["id"],when,"Please call after 2 PM")
        self.assertEqual(item["status"],"requested")
        self.assertEqual(self.db.metrics()["bookings_confirmed_externally"],0)
    def test_appointment_requires_future_timezone(self):
        lead=self.add()
        for when in ["2026-11-01T10:00:00","1999-01-01T10:00:00Z","nonsense"]:
            with self.subTest(when=when),self.assertRaises(Invalid):
                self.db.appointment(lead["id"],when)
    def test_events_auditable(self):
        lead=self.add()
        self.db.stage(lead["id"],"contacted")
        self.db.schedule(lead["id"])
        events=self.db.events()
        self.assertEqual(len(events),3)
        self.assertEqual({e["action"] for e in events},{"lead_captured","stage_changed","followups_drafted"})
    def test_missing_lead(self):
        with self.assertRaises(Missing):self.db.get_lead("missing")
        with self.assertRaises(Missing):self.db.stage("missing","won")
    def test_concurrent_same_email_one_lead(self):
        def create(_):return self.db.create_lead(self.lead)
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            results=list(pool.map(create,range(6)))
        self.assertEqual(self.db.metrics()["leads"],1)
        self.assertEqual(sum(not x["duplicate"] for x in results),1)
    def test_metrics(self):
        self.add()
        self.add(name="Omar Khan",email="omar@example.test",phone="+14155550003",urgency="researching",budget=0)
        m=self.db.metrics()
        self.assertEqual(m["leads"],2)
        self.assertEqual(m["hot"]+m["warm"]+m["cold"],2)
        self.assertFalse(m["live_crm_connected"])
    def test_consent_flags_never_inferred(self):
        d=normalized({"name":"Sam","phone":"+14155550008"})
        self.assertFalse(d["consent_email"]);self.assertFalse(d["consent_sms"])
if __name__=="__main__":unittest.main()
