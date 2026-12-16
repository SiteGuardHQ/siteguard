import unittest
from datetime import datetime, timezone
from domain_expiry import expiry_status

class DomainExpiryTests(unittest.TestCase):
    def test_expiry(self):
        now = datetime(2026, 12, 1, tzinfo=timezone.utc)
        record = {"objectClassName":"domain","ldhName":"example.com","events":[{"eventAction":"expiration","eventDate":"2026-12-15T00:00:00Z"}]}
        self.assertEqual(expiry_status("example.com", record, now)["state"], "warning")
        self.assertEqual(expiry_status("other.com", record, now)["state"], "unavailable")
        record["events"].append({"eventAction":"expiration","eventDate":"2027-12-15T00:00:00Z"})
        self.assertEqual(expiry_status("example.com", record, now)["state"], "unavailable")

    def test_invalid(self):
        for record in (None, {}, {"objectClassName":"domain","ldhName":"example.com","events":[None]}):
            self.assertEqual(expiry_status("example.com", record), {"state":"unavailable"})
