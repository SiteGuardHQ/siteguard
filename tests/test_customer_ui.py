import os
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from api import app

class CustomerUITests(unittest.TestCase):
    def test_all_flags_required(self):
        with TestClient(app) as client:
            for api, ui, pilot in (("0","0","1"), ("1","0","1"), ("0","1","1"), ("1","1","0")):
                with patch.dict(os.environ, {"SITEGUARD_CUSTOMER_API":api,"SITEGUARD_CUSTOMER_UI":ui,"SITEGUARD_PRIVATE_PILOT":pilot}):
                    for path in ("/customer","/customer.js"):
                        with self.subTest(api=api,ui=ui,path=path):
                            response=client.get(path)
                            self.assertEqual(response.status_code,404)
                            self.assertEqual(response.headers["cache-control"],"no-store")

    def test_private_workspace_assets(self):
        with patch.dict(os.environ, {"SITEGUARD_CUSTOMER_API":"1","SITEGUARD_CUSTOMER_UI":"1","SITEGUARD_REGISTRATION":"0","SITEGUARD_PRIVATE_PILOT":"1"}):
            with TestClient(app,base_url="https://siteguard.test") as client:
                page=client.get("/customer")
                script=client.get("/customer.js")
                self.assertEqual(page.status_code,200)
                self.assertEqual(script.status_code,200)
                self.assertIn("text/html",page.headers["content-type"])
                self.assertIn("application/javascript",script.headers["content-type"])
                for response in (page,script):
                    self.assertEqual(response.headers["cache-control"],"no-store")
                    self.assertEqual(response.headers["x-content-type-options"],"nosniff")
                    self.assertIn("frame-ancestors 'none'",response.headers["content-security-policy"])
                    self.assertIn("connect-src 'self'",response.headers["content-security-policy"])
                self.assertIn('src="/customer.js"',page.text)
                self.assertIn("delivery is not guaranteed",page.text)
                self.assertIn("verified recipient",page.text)
                self.assertIn('Public registration is not available',page.text)
                self.assertIn("credentials:'same-origin'",script.text)
                self.assertNotIn("innerHTML",script.text)
                self.assertEqual(client.get("/api/customer/sites").status_code,401)
                self.assertEqual(client.get("/api/customer/history").status_code,401)

                for path in ("/api/customer/sites", "/api/customer/history", "/api/customer/allowance"):
                    response = client.get(path)
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.headers["cache-control"], "no-store")
