import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from history import append_history
from notifications import notify_discord

class HistoryTests(unittest.TestCase):
    def test_append(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "history.jsonl"
            append_history(path, {"results": []})
            append_history(path, {"results": [1]})
            self.assertEqual([json.loads(line) for line in path.read_text().splitlines()], [{"results": []}, {"results": [1]}])

class NotificationTests(unittest.TestCase):
    @patch("notifications.urlopen")
    def test_disabled(self, send):
        self.assertEqual(notify_discord("", []), 0)
        send.assert_not_called()

    @patch("notifications.urlopen")
    def test_failure(self, send):
        result = {"url": "https://example.com/private?token=secret", "healthy": False}
        self.assertEqual(notify_discord("https://discord.com/api/webhooks/123/test", [result]), 1)
        payload = json.loads(send.call_args.args[0].data)
        self.assertNotIn("secret", payload["content"])
        self.assertEqual(payload["allowed_mentions"], {"parse": []})
