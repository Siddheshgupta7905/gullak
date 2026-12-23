"""Exercise a real Uvicorn process, static assets, and persistence across server restart."""
import http.cookiejar
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from gullak.clock import today

def run():
    root=Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close()
        url=f"http://127.0.0.1:{port}"
        env=os.environ|{"GULLAK_DB":str(Path(tmp)/"data.sqlite3"),"GULLAK_SECURE_COOKIE":"0","GULLAK_ORIGIN":url}
        browser=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def req(path,method="GET",payload=None,csrf=None):
            headers={"Origin":url}
            if csrf:headers["X-CSRF-Token"]=csrf
            body=None
            if payload is not None:
                body=json.dumps(payload).encode();headers["Content-Type"]="application/json"
            with browser.open(urllib.request.Request(url+path,data=body,headers=headers,method=method),timeout=5) as response:
                return response.read(),response.headers
        def start():
            process=subprocess.Popen([sys.executable,"-m","uvicorn","gullak.main:app","--host","127.0.0.1","--port",str(port)],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            for _ in range(100):
                try:
                    req("/api/health");return process
                except OSError:
                    if process.poll() is not None:break
                    time.sleep(.1)
            process.terminate()
            raise RuntimeError("Uvicorn failed to start")
        def stop(p):
            p.terminate()
            p.wait(timeout=8)
        proc=start()
        try:
            page,headers=req("/")
            assert b"Gullak" in page and "Content-Security-Policy" in headers
            js,headers=req("/static/app.js");assert b"async function api" in js
            css,_=req("/static/app.css");assert b"@media" in css
            icon,_=req("/static/favicon.png");assert icon.startswith(b"\x89PNG")
            creds={"username":"http-test","password":"live-http-test-password"}
            r,_=req("/api/auth/register","POST",creds);csrf=json.loads(r)["csrf"]
            account={"name":"HTTP test card","kind":"card","balance":1000000,"credit_limit":2000000,"due":100000,"due_date":today().isoformat(),"as_of":today().isoformat()}
            req("/api/accounts","POST",account,csrf)
            req("/api/plan","PUT",{"budget":400000,"target":30},csrf)
        finally:stop(proc)
        proc=start()
        try:
            r,_=req("/api/dashboard");d=json.loads(r)
            assert len(d["accounts"])==1
            assert d["stats"]["utilization"]==50.0
            assert d["saved_plan"]["after"]==30.0
            exported,headers=req("/api/export")
            assert json.loads(exported)["accounts"][0]["name"]=="HTTP test card"
            assert "attachment" in headers["Content-Disposition"]
        finally:stop(proc)
        print("Live HTTP smoke passed: health, HTML/CSS/JS/favicon, cookie session, credit entry, plan, restart persistence and export.")

if __name__=="__main__":
    run()
