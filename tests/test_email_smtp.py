import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from customer_sites import connect_sites
from customer_email import set_verified_recipient, enqueue_alert, deliver_batch
from pilot_policy import approve_target

class EmailSMTPTests(unittest.TestCase):
    def test_credential_and_single_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"accounts.db"
            Path(tmp,"smtp-password").write_text("test-only-secret")
            env = {"SITEGUARD_EMAIL_ENABLED":"1",
                   "SITEGUARD_SMTP_FROM":"alerts@example.com",
                   "SITEGUARD_SMTP_USERNAME":"alerts@example.com",
                   "SITEGUARD_SMTP_HOST":"smtp.gmail.com",
                   "CREDENTIALS_DIRECTORY":tmp}
            with patch.dict(os.environ,env), patch("customer_email.smtplib.SMTP_SSL") as transport:
                db = connect_sites(path)
                with db:
                    db.execute("INSERT INTO accounts VALUES (?,?,?)",("a","a@example.com","disabled"))
                    db.execute("INSERT INTO customer_sites VALUES (?,?,?)",("s","a","https://example.com/"))
                db.close()
                approve_target(path,"a","https://example.com/")
                set_verified_recipient(path,"a","a@example.com")
                db = connect_sites(path)
                with db:
                    enqueue_alert(db,"s","a","website_incident")
                db.close()
                smtp = transport.return_value.__enter__.return_value
                smtp.send_message.return_value = {}
                self.assertEqual(deliver_batch(path),1)
                self.assertEqual(deliver_batch(path),0)
                smtp.login.assert_called_once_with("alerts@example.com","test-only-secret")
                smtp.send_message.assert_called_once()
                self.assertEqual(str(smtp.send_message.call_args.args[0]["To"]),"a@example.com")
                self.assertEqual(transport.call_args.args,("smtp.gmail.com",465))
                db = connect_sites(path)
                self.assertEqual(db.execute("SELECT state FROM customer_email_outbox").fetchone()[0],"accepted")
                db.close()
