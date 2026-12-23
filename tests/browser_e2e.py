"""End-to-end browser checks. Starts its own server and temporary database."""
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from gullak.clock import today

def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        return sock.getsockname()[1]

def run():
    root=Path(__file__).resolve().parents[1]
    artifacts=Path(os.getenv("GULLAK_TEST_ARTIFACTS",str(root/"test-artifacts")))
    artifacts.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        port=free_port();base=f"http://127.0.0.1:{port}"
        env=os.environ|{"GULLAK_DB":str(Path(tmp)/"e2e.sqlite3"),"GULLAK_SECURE_COOKIE":"0"}
        with open(artifacts/"server.log","w") as log:
            server=subprocess.Popen([sys.executable,"-m","uvicorn","gullak.main:app","--host","127.0.0.1","--port",str(port)],cwd=root,env=env,stdout=log,stderr=log)
            try:
                for _ in range(100):
                    try:
                        urllib.request.urlopen(base+"/api/health",timeout=1).close();break
                    except OSError:time.sleep(.1)
                else:raise RuntimeError("Server did not start")
                with sync_playwright() as p:
                    executable=os.getenv("CHROMIUM_PATH")
                    browser=p.chromium.launch(headless=True,executable_path=executable or None,args=["--no-sandbox"])
                    page=browser.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
                    errors=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.on("console",lambda msg:errors.append(msg.text) if msg.type=="error" and "Failed to load resource" not in msg.text else None)
                    page.goto(base)
                    expect(page.get_by_role("heading",name="Welcome to Gullak")).to_be_visible()
                    page.screenshot(path=str(artifacts/"auth.png"),full_page=True)
                    page.get_by_role("button",name="Create an account").click()
                    page.get_by_label("Username").fill("browser-test")
                    page.get_by_label("Password").fill("browser-test-password-2026")
                    page.get_by_role("button",name="Create account",exact=True).click()
                    expect(page.get_by_role("heading",name="Your credit health")).to_be_visible()
                    expect(page.get_by_text("Start with your actual balances")).to_be_visible()
                    page.screenshot(path=str(artifacts/"empty.png"),full_page=True)
                    page.get_by_role("button",name="Add account",exact=True).click()
                    page.get_by_label("Account label").fill("Test card")
                    page.get_by_label("Outstanding balance (₹)").fill("75000")
                    page.get_by_label("Credit limit (₹)").fill("100000")
                    page.get_by_label("Remaining amount due (₹)").fill("5000")
                    page.get_by_label("Due date").fill((today()+timedelta(days=3)).isoformat())
                    page.get_by_role("dialog").get_by_role("button",name="Add account",exact=True).click()
                    expect(page.get_by_text("75%",exact=True)).to_be_visible()
                    page.get_by_role("button",name="Add score",exact=True).click()
                    page.get_by_label("Reported score").fill("680")
                    page.get_by_label("Report date").fill((today()-timedelta(days=30)).isoformat())
                    page.get_by_role("button",name="Save score").click()
                    expect(page.get_by_text("680",exact=True)).to_be_visible()
                    page.get_by_role("button",name="Update score").click()
                    page.get_by_label("Reported score").fill("700")
                    page.get_by_role("button",name="Save score").click()
                    expect(page.get_by_text("700",exact=True)).to_be_visible()
                    page.screenshot(path=str(artifacts/"overview.png"),full_page=True)
                    page.get_by_role("link",name="Credit accounts").click()
                    page.get_by_role("button",name="Add account",exact=True).click()
                    page.get_by_label("Account label").fill("Test loan")
                    page.get_by_label("Account type").select_option("loan")
                    page.get_by_label("Outstanding balance (₹)").fill("120000")
                    page.get_by_label("Remaining amount due (₹)").fill("3000")
                    page.get_by_label("Due date").fill((today()-timedelta(days=1)).isoformat())
                    page.get_by_role("dialog").get_by_role("button",name="Add account",exact=True).click()
                    expect(page.get_by_role("cell",name="Test loan",exact=False)).to_be_visible()
                    page.get_by_role("link",name="Repayment plan").click()
                    page.get_by_label("Funds available").fill("48000")
                    page.get_by_role("button",name="Calculate plan").click()
                    expect(page.get_by_text("30%",exact=True).first).to_be_visible()
                    expect(page.get_by_text("₹40,000",exact=True).first).to_be_visible()
                    page.get_by_role("button",name="Save budget preferences").click()
                    expect(page.get_by_text("Budget preferences saved.")).to_be_visible()
                    page.screenshot(path=str(artifacts/"plan.png"),full_page=True)
                    page.reload()
                    expect(page.get_by_text("30%",exact=True).first).to_be_visible()
                    page.get_by_role("link",name="Credit history").click()
                    expect(page.get_by_text("+20",exact=True)).to_be_visible()
                    expect(page.locator("#score-chart")).to_be_visible()
                    page.get_by_label("Last review date").fill(today().isoformat())
                    page.get_by_role("button",name="Save review date").click()
                    expect(page.get_by_text("Review date saved.")).to_be_visible()
                    page.screenshot(path=str(artifacts/"progress.png"),full_page=True)
                    page.get_by_role("link",name="Credit accounts").click()
                    row=page.get_by_role("row").filter(has_text="Test card")
                    with page.expect_download() as download:
                        row.get_by_role("button",name="Calendar").click()
                    assert download.value.suggested_filename.endswith(".ics")
                    row.get_by_role("button",name="Record payment").click()
                    page.get_by_label("Amount paid (₹)").fill("5000")
                    page.get_by_label("Updated outstanding balance").fill("70000")
                    page.get_by_label("Updated remaining due").fill("0")
                    page.get_by_role("dialog").get_by_role("button",name="Record payment").click()
                    expect(page.get_by_text("Repayment recorded and account updated.")).to_be_visible()
                    expect(page.get_by_text("₹70,000",exact=True)).to_be_visible()
                    page.screenshot(path=str(artifacts/"accounts.png"),full_page=True)
                    row=page.get_by_role("row").filter(has_text="Test card").first
                    row.get_by_role("button",name="Edit").click()
                    page.get_by_label("Account label").fill("Updated test card")
                    page.get_by_role("button",name="Save changes").click()
                    expect(page.get_by_text("Updated test card",exact=True)).to_be_visible()
                    page.set_viewport_size({"width":390,"height":844})
                    page.get_by_role("link",name="Overview").click()
                    expect(page.get_by_role("heading",name="Your credit health")).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Mobile layout overflows"
                    page.screenshot(path=str(artifacts/"mobile.png"),full_page=True)
                    page.get_by_role("link",name="Settings",exact=True).click()
                    with page.expect_download() as download:page.get_by_role("link",name="Download data (JSON)").click()
                    assert download.value.suggested_filename=="gullak-data.json"
                    page.get_by_role("button",name="Sign out",exact=True).last.click()
                    expect(page.get_by_role("heading",name="Welcome to Gullak")).to_be_visible()
                    page.get_by_label("Username").fill("browser-test")
                    page.get_by_label("Password").fill("browser-test-password-2026")
                    page.get_by_role("button",name="Sign in",exact=True).click()
                    expect(page.get_by_text("700",exact=True)).to_be_visible()
                    page.get_by_role("link",name="Settings",exact=True).click()
                    page.get_by_role("button",name="Delete account").click()
                    page.get_by_label("Confirm password").fill("browser-test-password-2026")
                    page.get_by_role("button",name="Delete permanently").click()
                    expect(page.get_by_role("heading",name="Welcome to Gullak")).to_be_visible()
                    assert not errors,errors
                    browser.close()
                    print("Browser E2E passed: register, credit cards and loans, scores, plan, persistence, report review, calendar download, payment, edit, mobile, data export, logout/login, deletion.")
            finally:
                server.terminate()
                try:server.wait(timeout=5)
                except subprocess.TimeoutExpired:server.kill()

if __name__=="__main__":run()
