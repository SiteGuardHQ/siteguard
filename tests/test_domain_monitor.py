import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing
from customer_sites import connect_sites
from pilot_policy import approve_target, revoke_target
from domain_monitor import configure_domain, save_observation

class DomainMonitorTests(unittest.TestCase):
    def test_approval_and_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"accounts.db"
            url = "https://www.example.com/"
            with closing(connect_sites(path)) as db, db:
                db.execute("INSERT INTO accounts VALUES ('a','a@example.com','disabled')")
                db.execute("INSERT INTO customer_sites VALUES ('s','a',?)",(url,))
            with self.assertRaises(PermissionError):
                configure_domain(path,"a","s","example.com")
            approve_target(path,"a",url)
            with self.assertRaises(PermissionError):
                configure_domain(path,"other","s","example.com")
            with self.assertRaises(ValueError):
                configure_domain(path,"a","s","other.com")
            configure_domain(path,"a","s","example.com")
            now = datetime(2026,12,1,tzinfo=timezone.utc)
            record = {"objectClassName":"domain","ldhName":"example.com","events":[{"eventAction":"expiration","eventDate":"2026-12-15T00:00:00Z"}]}
            for item in (record,{},record):
                save_observation(path,"a","s","example.com",item,now)
            with closing(connect_sites(path)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM customer_alerts WHERE kind='domain_expiring'").fetchone()[0],1)
            revoke_target(path,"a",url)
            self.assertIsNone(save_observation(path,"a","s","example.com",record,now))
