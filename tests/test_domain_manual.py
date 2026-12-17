import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta
from contextlib import closing
from unittest.mock import patch
from customer_sites import connect_sites
from pilot_policy import approve_target, revoke_target
from domain_monitor import configure_domain, save_observation
from domain_manual import set_renewal_date, process_reminder
from customer_email import set_verified_recipient
from domain_scheduler import run_batch

class ManualDomainTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"accounts.db"
        self.url = "https://example.com/"
        with closing(connect_sites(self.path)) as db, db:
            db.execute("INSERT INTO accounts VALUES ('a','a@example.com','disabled')")
            db.execute("INSERT INTO accounts VALUES ('b','b@example.com','disabled')")
            db.execute("INSERT INTO customer_sites VALUES ('s','a',?)",(self.url,))
        approve_target(self.path,"a",self.url)
        configure_domain(self.path,"a","s","example.com")
        set_renewal_date(self.path,"a","s","2027-01-31")
        self.expiry = datetime(2027,1,31,tzinfo=timezone.utc)

    def test_thresholds_and_email(self):
        set_verified_recipient(self.path,"a","a@example.com")
        with patch.dict("os.environ",{"SITEGUARD_EMAIL_ENABLED":"1","SITEGUARD_DOMAIN_WORKER":"1"}):
            for days in (31,30,14,7,1,0,-1):
                now = self.expiry-timedelta(days=days)
                self.assertEqual(run_batch(self.path,lambda _:None,now),1)
                self.assertFalse(process_reminder(self.path,"a","s",now))
            with closing(connect_sites(self.path)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM customer_alerts WHERE kind='domain_manual_renewal'").fetchone()[0],5)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM customer_email_outbox WHERE kind='domain_manual_renewal'").fetchone()[0],1)

    def test_approval_and_validation(self):
        with self.assertRaises(PermissionError):
            set_renewal_date(self.path,"b","s","2027-01-31")
        with self.assertRaises(ValueError):
            set_renewal_date(self.path,"a","s","2027-02-30")
        revoke_target(self.path,"a",self.url)
        self.assertFalse(process_reminder(self.path,"a","s",self.expiry))
        with self.assertRaises(PermissionError):
            set_renewal_date(self.path,"a","s",None)

    def test_registry_precedence_and_clear(self):
        record = {"objectClassName":"domain","ldhName":"example.com","events":[{"eventAction":"expiration","eventDate":"2028-01-31T00:00:00Z"}]}
        save_observation(self.path,"a","s","example.com",record,self.expiry)
        self.assertFalse(process_reminder(self.path,"a","s",self.expiry))
        set_renewal_date(self.path,"a","s",None)
        save_observation(self.path,"a","s","example.com",None,self.expiry)
        self.assertFalse(process_reminder(self.path,"a","s",self.expiry))

    def test_changed_date_cancels_pending_reminder(self):
        set_verified_recipient(self.path,"a","a@example.com")
        with patch.dict("os.environ",{"SITEGUARD_EMAIL_ENABLED":"1"}):
            self.assertTrue(process_reminder(self.path,"a","s",self.expiry))
            set_renewal_date(self.path,"a","s","2028-01-31")
            with closing(connect_sites(self.path)) as db:
                self.assertEqual(db.execute("SELECT state FROM customer_email_outbox").fetchall(),[("cancelled",)])
            self.assertFalse(process_reminder(self.path,"a","s",self.expiry))

    def test_registry_recovery_cancels_manual_email(self):
        set_verified_recipient(self.path,"a","a@example.com")
        with patch.dict("os.environ",{"SITEGUARD_EMAIL_ENABLED":"1"}):
            self.assertTrue(process_reminder(self.path,"a","s",self.expiry))
            record = {"objectClassName":"domain","ldhName":"example.com","events":[{"eventAction":"expiration","eventDate":"2028-01-31T00:00:00Z"}]}
            save_observation(self.path,"a","s","example.com",record,self.expiry)
            with closing(connect_sites(self.path)) as db:
                self.assertEqual(db.execute("SELECT state FROM customer_email_outbox").fetchall(),[("cancelled",)])

    def test_mapping_change_discards_manual_date(self):
        with closing(connect_sites(self.path)) as db, db:
            db.execute("UPDATE customer_sites SET url='https://www.example.com/' WHERE id='s'")
        approve_target(self.path,"a","https://www.example.com/")
        set_verified_recipient(self.path,"a","a@example.com")
        with patch.dict("os.environ",{"SITEGUARD_EMAIL_ENABLED":"1"}):
            self.assertTrue(process_reminder(self.path,"a","s",self.expiry))
            configure_domain(self.path,"a","s","www.example.com")
            configure_domain(self.path,"a","s","example.com")
            self.assertFalse(process_reminder(self.path,"a","s",self.expiry))
            with closing(connect_sites(self.path)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM customer_domain_manual").fetchone()[0],0)
                self.assertEqual(db.execute("SELECT state FROM customer_email_outbox").fetchall(),[("cancelled",)])
