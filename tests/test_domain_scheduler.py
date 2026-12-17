import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta
from contextlib import closing
from unittest.mock import patch, Mock
from customer_sites import connect_sites
from pilot_policy import approve_target, revoke_target
from domain_monitor import configure_domain
from domain_scheduler import run_batch

class DomainSchedulerTests(unittest.TestCase):
    def test_scheduler(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"accounts.db"
            url = "https://www.example.com/"
            with closing(connect_sites(path)) as db, db:
                db.execute("INSERT INTO accounts VALUES ('a','a@example.com','disabled')")
                db.execute("INSERT INTO customer_sites VALUES ('s','a',?)",(url,))
            approve_target(path,"a",url)
            configure_domain(path,"a","s","example.com")
            now = datetime(2026,12,1,tzinfo=timezone.utc)
            record = {"objectClassName":"domain","ldhName":"example.com","events":[{"eventAction":"expiration","eventDate":"2026-12-15T00:00:00Z"}]}
            collector = Mock(return_value=record)
            with patch.dict("os.environ",{"SITEGUARD_DOMAIN_WORKER":"0"}):
                self.assertEqual(run_batch(path,collector,now),0)
                collector.assert_not_called()
            with patch.dict("os.environ",{"SITEGUARD_DOMAIN_WORKER":"1"}):
                self.assertEqual(run_batch(path,collector,now),1)
                collector.assert_called_once_with("example.com")
                self.assertEqual(run_batch(path,collector,now+timedelta(hours=1)),0)
                def revoke(domain):
                    revoke_target(path,"a",url)
                    return record
                run_batch(path,revoke,now+timedelta(days=2))
                with closing(connect_sites(path)) as db:
                    self.assertEqual(db.execute("SELECT checked_at FROM customer_domains WHERE site_id='s'").fetchone()[0],now.isoformat())
                self.assertEqual(run_batch(path,collector,now+timedelta(days=3)),0)
                collector.assert_called_once()
