import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from customer_sites import connect_sites
from customer_email import set_verified_recipient, enqueue_alert, claim_one
from pilot_policy import approve_target, revoke_target

class EmailApprovalTests(unittest.TestCase):
    def test_revocation_blocks_claim(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"SITEGUARD_EMAIL_ENABLED":"1"}):
            path = Path(tmp)/"accounts.db"
            url = "https://example.com/"
            db = connect_sites(path)
            with db:
                db.execute("INSERT INTO accounts VALUES (?,?,?)", ("a","a@example.com","disabled"))
                db.execute("INSERT INTO customer_sites VALUES (?,?,?)", ("s","a",url))
            db.close()
            set_verified_recipient(path,"a","a@example.com")
            db = connect_sites(path)
            with db:
                enqueue_alert(db,"s","a","website_incident")
                self.assertEqual(db.execute("SELECT COUNT(*) FROM customer_email_outbox").fetchone()[0],0)
            db.close()
            approve_target(path,"a",url)
            db = connect_sites(path)
            with db:
                enqueue_alert(db,"s","a","website_incident")
                self.assertEqual(db.execute("SELECT COUNT(*) FROM customer_email_outbox").fetchone()[0],1)
            db.close()
            revoke_target(path,"a",url)
            self.assertIsNone(claim_one(path))
            approve_target(path,"a",url)
            self.assertIsNone(claim_one(path))
            db = connect_sites(path)
            with db:
                enqueue_alert(db,"s","a","website_incident")
            db.close()
            self.assertIsNotNone(claim_one(path))
            self.assertIsNone(claim_one(path))
