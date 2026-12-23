import os
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from fastapi.testclient import TestClient
from gullak.main import app
from gullak.clock import today

class APITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old_db=os.environ.get("GULLAK_DB")
        os.environ["GULLAK_DB"]=str(Path(self.tmp.name)/"db.sqlite3")
        self.client=TestClient(app);self.client.__enter__()
        self.creds={"username":"test-account","password":"test-password-12345"}
        r=self.client.post("/api/auth/register",json=self.creds);self.assertEqual(r.status_code,201,r.text)
        self.headers={"X-CSRF-Token":r.json()["csrf"]}
        self.account={"name":"Test credit card","kind":"card","balance":7500000,"credit_limit":10000000,"due":500000,
                      "due_date":(today()+timedelta(days=2)).isoformat(),"as_of":today().isoformat()}
    def tearDown(self):
        self.client.__exit__(None,None,None);self.tmp.cleanup()
        if self.old_db is None:os.environ.pop("GULLAK_DB",None)
        else:os.environ["GULLAK_DB"]=self.old_db
    def create(self):
        r=self.client.post("/api/accounts",headers=self.headers,json=self.account)
        self.assertEqual(r.status_code,201,r.text);return r.json()["id"]
    def test_auth_csrf_origin_and_headers(self):
        self.assertEqual(self.client.post("/api/accounts",json=self.account).status_code,403)
        self.assertEqual(self.client.post("/api/accounts",json=self.account,headers={**self.headers,"Origin":"https://bad.invalid"}).status_code,403)
        self.assertEqual(self.client.get("/api/dashboard").headers["cache-control"],"no-store")
        self.assertIn("frame-ancestors 'none'",self.client.get("/").headers["content-security-policy"])
        self.assertEqual(self.client.post("/api/auth/logout",headers=self.headers).status_code,200)
        self.assertEqual(self.client.get("/api/dashboard").status_code,401)
        self.assertEqual(self.client.post("/api/auth/login",json={**self.creds,"password":"wrong-password"}).status_code,401)
        r=self.client.post("/api/auth/login",json=self.creds);self.assertEqual(r.status_code,200)
        self.assertIn("httponly",r.headers["set-cookie"].lower())
    def test_account_validation_and_plan(self):
        aid=self.create()
        for patch in [{"balance":-1},{"balance":1.5},{"credit_limit":0},{"due_date":None},{"kind":"loan"},{"due":9000000},{"as_of":(today()+timedelta(days=1)).isoformat()}]:
            self.assertEqual(self.client.post("/api/accounts",headers=self.headers,json=self.account|patch).status_code,422)
        plan={"budget":4500000,"target":30}
        r=self.client.put("/api/plan",headers=self.headers,json=plan)
        self.assertEqual(r.status_code,200);self.assertEqual(r.json()["after"],30.0)
        d=self.client.get("/api/dashboard").json()
        self.assertEqual(d["preferences"]["budget"],4500000)
        self.assertEqual(d["saved_plan"]["before"],75.0)
        self.assertEqual(d["stats"]["due_30"],500000)
        self.assertEqual(self.client.put(f"/api/accounts/{aid}",headers=self.headers,json=self.account|{"version":99}).status_code,409)
        self.assertEqual(self.client.put(f"/api/accounts/{aid}",headers=self.headers,json=self.account|{"version":1,"balance":6000000}).status_code,200)
        self.assertEqual(self.client.get("/api/dashboard").json()["stats"]["utilization"],60.0)
    def test_payment_idempotency_and_version(self):
        aid=self.create()
        p={"version":1,"amount":500000,"paid_on":today().isoformat(),"balance":7000000,"due":0,
           "due_date":None,"as_of":today().isoformat(),"request_key":"request-1234567890"}
        url=f"/api/accounts/{aid}/payments"
        r=self.client.post(url,headers=self.headers,json=p);self.assertEqual(r.status_code,201,r.text)
        self.assertEqual(self.client.post(url,headers=self.headers,json=p).json()["replayed"],True)
        self.assertEqual(self.client.post(url,headers=self.headers,json=p|{"amount":100}).status_code,409)
        self.assertEqual(self.client.post(url,headers=self.headers,json=p|{"request_key":"request-1234567891"}).status_code,409)
        d=self.client.get("/api/dashboard").json();self.assertEqual(d["payment_count"],1);self.assertEqual(d["accounts"][0]["balance"],7000000)
        self.assertEqual(self.client.delete(f"/api/accounts/{aid}",headers=self.headers).status_code,200)
        d=self.client.get("/api/dashboard").json();self.assertEqual(d["accounts"],[]);self.assertIsNone(d["payments"][0]["account_id"])
    def test_score_and_review_validation(self):
        s={"bureau":"CIBIL","score":700,"observed_on":today().isoformat()}
        r=self.client.post("/api/scores",headers=self.headers,json=s);self.assertEqual(r.status_code,201)
        sid=r.json()["id"]
        self.assertEqual(self.client.post("/api/scores",headers=self.headers,json=s).status_code,409)
        self.assertEqual(self.client.post("/api/scores",headers=self.headers,json=s|{"score":901}).status_code,422)
        self.assertEqual(self.client.post("/api/scores",headers=self.headers,json=s|{"observed_on":(today()+timedelta(days=1)).isoformat()}).status_code,422)
        self.assertEqual(self.client.put("/api/review",headers=self.headers,json={"review_date":today().isoformat()}).status_code,200)
        self.assertEqual(self.client.get("/api/dashboard").json()["preferences"]["review_date"],today().isoformat())
        self.assertEqual(self.client.delete(f"/api/scores/{sid}",headers=self.headers).status_code,200)
    def test_isolation_export_delete(self):
        aid=self.create()
        other=TestClient(app)
        r=other.post("/api/auth/register",json={"username":"other-test","password":"another-long-password"})
        headers={"X-CSRF-Token":r.json()["csrf"]}
        self.assertEqual(other.get("/api/dashboard").json()["accounts"],[])
        self.assertEqual(other.delete(f"/api/accounts/{aid}",headers=headers).status_code,404)
        self.assertEqual(other.put(f"/api/accounts/{aid}",headers=headers,json=self.account|{"version":1}).status_code,404)
        export=self.client.get("/api/export").json()
        self.assertEqual(export["accounts"][0]["id"],aid)
        self.assertNotIn("password_hash",export)
        self.assertEqual(self.client.request("DELETE","/api/profile",headers=self.headers,json={"password":"wrong"}).status_code,403)
        self.assertEqual(self.client.request("DELETE","/api/profile",headers=self.headers,json={"password":self.creds["password"]}).status_code,200)
        self.assertEqual(self.client.get("/api/dashboard").status_code,401)
        self.assertEqual(self.client.post("/api/auth/login",json=self.creds).status_code,401)
    def test_rate_limit(self):
        for _ in range(14):
            self.assertEqual(self.client.post("/api/auth/login",json=self.creds|{"password":"wrong-password"}).status_code,401)
        self.assertEqual(self.client.post("/api/auth/login",json=self.creds).status_code,429)
    def test_change_password_revokes_other_sessions(self):
        other=TestClient(app)
        self.assertEqual(other.post("/api/auth/login",json=self.creds).status_code,200)
        payload={"current_password":self.creds["password"],"new_password":"replacement-password-12345"}
        self.assertEqual(self.client.put("/api/auth/password",headers=self.headers,json=payload|{"current_password":"incorrect-password"}).status_code,403)
        r=self.client.put("/api/auth/password",headers=self.headers,json=payload)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(other.get("/api/dashboard").status_code,401)
        self.assertEqual(self.client.get("/api/dashboard").status_code,200)
        self.assertEqual(self.client.post("/api/auth/logout",headers={"X-CSRF-Token":r.json()["csrf"]}).status_code,200)
        self.assertEqual(self.client.post("/api/auth/login",json=self.creds).status_code,401)
        self.assertEqual(self.client.post("/api/auth/login",json=self.creds|{"password":payload["new_password"]}).status_code,200)

    def test_remove_payment_keeps_balance(self):
        aid=self.create()
        p={"version":1,"amount":500000,"paid_on":today().isoformat(),"balance":7000000,"due":0,
           "due_date":None,"as_of":today().isoformat(),"request_key":"request-1234567890"}
        r=self.client.post(f"/api/accounts/{aid}/payments",headers=self.headers,json=p)
        self.assertEqual(r.status_code,201);pid=r.json()["id"]
        other=TestClient(app)
        r=other.post("/api/auth/register",json={"username":"second-test","password":"another-long-password"})
        self.assertEqual(other.delete(f"/api/payments/{pid}",headers={"X-CSRF-Token":r.json()["csrf"]}).status_code,404)
        self.assertEqual(self.client.delete(f"/api/payments/{pid}",headers=self.headers).status_code,200)
        d=self.client.get("/api/dashboard").json()
        self.assertEqual(d["payment_count"],0)
        self.assertEqual(d["accounts"][0]["balance"],7000000)
        self.assertEqual(self.client.delete(f"/api/payments/{pid}",headers=self.headers).status_code,404)
