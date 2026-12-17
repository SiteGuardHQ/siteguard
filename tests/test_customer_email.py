import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from contextlib import closing
from accounts import create_account
from sessions import create_session
from customer_sites import add_site, connect_sites, remove_site
from customer_alerts import record_alerts
from pilot_policy import approve_target
from customer_email import set_verified_recipient, enqueue_alert, deliver_batch, build_message, DAILY_LIMIT

class CustomerEmailTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name)/"accounts.db"
        self.account = create_account(self.path,"pilot@example.com","long test password")
        self.token = create_session(self.path,self.account)
        approve_target(self.path,self.account,"https://example.com/private")
        self.site = add_site(self.path,self.token,"https://example.com/private",require_approval=True)

    def enqueue(self, kind="website_incident"):
        with closing(connect_sites(self.path)) as db, db:
            enqueue_alert(db,self.site,self.account,kind)

    def test_disabled_by_default(self):
        with patch.dict(os.environ,{"SITEGUARD_EMAIL_ENABLED":"0"}):
            self.enqueue()
            send = Mock()
            self.assertEqual(deliver_batch(self.path,send),0)
            send.assert_not_called()

    def test_verified_recipient_and_deduplication(self):
        with patch.dict(os.environ,{"SITEGUARD_EMAIL_ENABLED":"1","SITEGUARD_SMTP_FROM":"alerts@example.org"}):
            self.enqueue()
            send = Mock()
            self.assertEqual(deliver_batch(self.path,send),0)
            with self.assertRaises(ValueError):
                set_verified_recipient(self.path,self.account,"other@example.com")
            set_verified_recipient(self.path,self.account,"pilot@example.com")
            for _ in range(3):
                with closing(connect_sites(self.path)) as db, db:
                    record_alerts(db,self.site,self.account,{"status":503,"healthy":False},"2026-12-07T10:00:00+00:00")
            self.assertEqual(deliver_batch(self.path,send),1)
            self.assertEqual(deliver_batch(self.path,send),0)
            send.assert_called_once()
            msg = send.call_args.args[0]
            self.assertEqual(str(msg["To"]),"pilot@example.com")
            self.assertIn("example.com",msg.get_content())
            self.assertNotIn("private",msg.get_content())
            self.assertNotIn("secret",msg.get_content())

    def test_uncertain_delivery_is_not_retried(self):
        with patch.dict(os.environ,{"SITEGUARD_EMAIL_ENABLED":"1","SITEGUARD_SMTP_FROM":"alerts@example.org"}):
            set_verified_recipient(self.path,self.account,"pilot@example.com")
            self.enqueue()
            send = Mock(side_effect=OSError("sensitive provider diagnostic"))
            self.assertEqual(deliver_batch(self.path,send),1)
            self.assertEqual(deliver_batch(self.path,send),0)
            send.assert_called_once()

    def test_consent_withdrawal_and_deleted_site(self):
        with patch.dict(os.environ,{"SITEGUARD_EMAIL_ENABLED":"1","SITEGUARD_SMTP_FROM":"alerts@example.org"}):
            set_verified_recipient(self.path,self.account,"pilot@example.com")
            self.enqueue()
            set_verified_recipient(self.path,self.account,None)
            send = Mock()
            self.assertEqual(deliver_batch(self.path,send),0)
            set_verified_recipient(self.path,self.account,"pilot@example.com")
            self.enqueue()
            remove_site(self.path,self.token,self.site)
            self.assertEqual(deliver_batch(self.path,send),0)
            send.assert_not_called()

    def test_limits(self):
        with patch.dict(os.environ,{"SITEGUARD_EMAIL_ENABLED":"1","SITEGUARD_SMTP_FROM":"alerts@example.org"}):
            set_verified_recipient(self.path,self.account,"pilot@example.com")
            for _ in range(DAILY_LIMIT+3):
                self.enqueue()
            send = Mock()
            self.assertEqual(deliver_batch(self.path,send),5)
            for _ in range(3):
                deliver_batch(self.path,send)
            self.assertEqual(deliver_batch(self.path,send),0)
            self.assertEqual(send.call_count,DAILY_LIMIT)

    def test_query_redaction(self):
        msg = build_message("alerts@example.org","pilot@example.com","https://example.com/private?key=secret","website_incident")
        self.assertNotIn("secret",msg.get_content())
        self.assertNotIn("private",msg.get_content())

    def test_header_injection(self):
        with self.assertRaises(ValueError):
            build_message("alerts@example.org","pilot@example.com\nBcc: other@example.com","https://example.com","website_incident")
