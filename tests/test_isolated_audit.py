import unittest
from unittest.mock import Mock, patch
from isolated_audit import handle_request, audit_via_socket, MAX_REQUEST
from audit_worker import main

class IsolatedAuditTests(unittest.TestCase):
    def test_valid_request(self):
        collector = Mock(return_value={"state":"unavailable","raw":"discard"})
        self.assertEqual(handle_request(b'{"url":"https://example.com/"}\n',collector),{"state":"unavailable"})
        collector.assert_called_once_with("https://example.com/","https://example.com/")

    def test_reject_invalid_requests(self):
        collector = Mock()
        for raw in (b'{}\n',b'{"url":"http://example.com"}\n',
                    b'{"url":"https://example.com/?a=b"}\n',
                    b'{"url":"https://127.0.0.1/"}\n',
                    b'{"url":"https://example.com/","extra":true}\n',
                    b'x'*(MAX_REQUEST+1),b'{"url":"https://example.com/"}'):
            self.assertEqual(handle_request(raw,collector),{"state":"unavailable"})
        collector.assert_not_called()

    def test_no_socket_fallback(self):
        with patch("isolated_audit.socket.socket") as sock:
            sock.return_value.__enter__.return_value.connect.side_effect = OSError("missing socket")
            with self.assertRaises(OSError):
                audit_via_socket("https://example.com/")

    def test_worker_disabled(self):
        with patch.dict("os.environ",{},clear=True), patch("audit_worker.run_one") as run:
            with self.assertRaises(SystemExit):
                main()
            run.assert_not_called()
