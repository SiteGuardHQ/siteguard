import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock
from isolated_checker import handle_request, check_via_socket, failure, sanitize, MAX_REQUEST

class IsolatedCheckerTests(unittest.TestCase):
    def test_only_url_accepted(self):
        checker = Mock(return_value={"status": 200, "response_ms": 20, "healthy": False, "secret": "hidden"})
        for raw in (b'{}\n', b'{"url":"https://example.com","account_id":"a"}\n', b'{"url":"http://127.0.0.1"}\n', b'bad\n', b'x'*(MAX_REQUEST+1), b'{"url":"https://example.com"}'):
            self.assertEqual(handle_request(raw, checker), failure())
        checker.assert_not_called()
        result = handle_request(b'{"url":"https://example.com"}\n', checker)
        checker.assert_called_once_with("https://example.com/")
        self.assertEqual(result, {"status": 200, "response_ms": 20, "healthy": True, "redirect_followed": False})

    def test_result_fields(self):
        for result in ({"status": True,"response_ms": 2}, {"status": 200,"response_ms": -1}, {"status": 600,"response_ms": 1}, {"status": 200,"response_ms": 30001}):
            self.assertEqual(sanitize(result), failure())
        self.assertFalse(sanitize({"status":302,"response_ms":15})["healthy"])

    def test_socket_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder)/"checker.sock")
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as server:
                server.bind(path)
                server.listen(1)
                received = []
                def serve():
                    with server.accept()[0] as conn, conn.makefile("rb") as stream:
                        received.append(json.loads(stream.readline()))
                        conn.sendall(b'{"status":200,"response_ms":12,"extra":"discard"}\n')
                thread = threading.Thread(target=serve, daemon=True)
                thread.start()
                self.assertEqual(check_via_socket("https://example.com",path), {"status":200,"response_ms":12,"healthy":True,"redirect_followed":False})
                thread.join(2)
                self.assertEqual(received, [{"url":"https://example.com/"}])

    def test_missing_socket_fails_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(OSError):
                check_via_socket("https://example.com",str(Path(folder)/"missing.sock"))

    def test_certificate_metadata_is_preserved_and_filtered(self):
        certificate = {"status":"warning","expires_at":"2027-01-01T00:00:00+00:00","days_remaining":25,"secret":"discard"}
        result = sanitize({"status":200,"response_ms":12,"certificate":certificate})
        self.assertTrue(result["healthy"])
        self.assertEqual(result["certificate"], {"status":"warning","expires_at":"2027-01-01T00:00:00+00:00","days_remaining":25})
        self.assertEqual(sanitize(result), result)
        result = sanitize({"status":None,"response_ms":None,"certificate":{"status":"error","expires_at":None,"days_remaining":None}})
        self.assertFalse(result["healthy"])
        self.assertEqual(result["certificate"]["status"],"error")
        self.assertEqual(sanitize(result),result)
        for malformed in ({"status":"valid","expires_at":"not a date","days_remaining":45}, {"status":"warning","expires_at":"2027-01-01T00:00:00","days_remaining":25}, {"status":"valid","expires_at":"2027-01-01T00:00:00+00:00","days_remaining":True}):
            self.assertEqual(sanitize({"status":200,"response_ms":12,"certificate":malformed})["certificate"]["status"],"unknown")
