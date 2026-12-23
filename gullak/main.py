from .clock import today as india_today
import hashlib
import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .db import connect, init, rows
from .engine import overview, make_plan, actions
from .models import Account, AccountEdit, Credentials, DeleteAccount, PasswordChange, Payment, Plan, Review, Score
from .security import COOKIE, DUMMY_HASH, current_user, digest, hash_password, issue_session, rate_limit, verify_password

STATIC=Path(__file__).parent/"static"

@asynccontextmanager
async def lifespan(app):
    init()
    yield

app=FastAPI(title="Gullak API",version="1.0.0",lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
if os.getenv("GULLAK_HOSTS"):
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=os.environ["GULLAK_HOSTS"].split(","))

@app.middleware("http")
async def security_headers(request,call_next):
    if request.method not in ("GET","HEAD","OPTIONS"):
        origin=request.headers.get("origin")
        expected=os.getenv("GULLAK_ORIGIN") or str(request.base_url).rstrip("/")
        if origin and origin!=expected:
            return JSONResponse({"detail":"Cross-origin requests are not permitted."},403)
        if request.headers.get("sec-fetch-site")=="cross-site":
            return JSONResponse({"detail":"Cross-site requests are not permitted."},403)
        length=request.headers.get("content-length")
        if length and (not length.isdigit() or int(length)>32768):
            return JSONResponse({"detail":"Request is too large."},413)
        # Bound chunked bodies too. Starlette caches the body for downstream parsing.
        if request.headers.get("transfer-encoding"):
            size=0
            async for chunk in request.stream():
                size+=len(chunk)
                if size>32768: return JSONResponse({"detail":"Request is too large."},413)
            # Do not accept chunked mutation requests; clients send JSON with length.
            return JSONResponse({"detail":"Send a JSON request with Content-Length."},411)
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=(), payment=()"
    response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'"
    if request.url.path.startswith("/api") or request.url.path=="/": response.headers["Cache-Control"]="no-store"
    if os.getenv("GULLAK_SECURE_COOKIE")=="1": response.headers["Strict-Transport-Security"]="max-age=31536000"
    return response

@app.exception_handler(RequestValidationError)
async def invalid(request,exc):
    errors=[]
    for e in exc.errors():
        field=".".join(str(x) for x in e["loc"] if x!="body")
        errors.append(f"{field}: {e['msg']}" if field else e["msg"])
    return JSONResponse({"detail": "; ".join(errors)},422)

@app.exception_handler(sqlite3.OperationalError)
async def database_unavailable(request, exc):
    if "locked" in str(exc).lower() or "busy" in str(exc).lower():
        return JSONResponse({"detail":"The database is busy. Please retry."},503,headers={"Retry-After":"2"})
    return JSONResponse({"detail":"Unable to access saved information. Please try again later."},500)

@app.get("/api/health")
def health():
    with connect() as db: db.execute("SELECT 1").fetchone()
    return {"status":"ok"}

@app.post("/api/auth/register",status_code=201)
def register(body:Credentials,request:Request,response:Response):
    rate_limit(request)
    pwd=hash_password(body.password)
    with connect() as db:
        try:
            user_id=db.execute("INSERT INTO users(username,password_hash,created_at) VALUES(?,?,?)",
              (body.username.lower(),pwd,datetime.now(timezone.utc).isoformat())).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(409,"Choose another username.")
        csrf=issue_session(db,user_id,response,request)
    return {"username":body.username.lower(),"csrf":csrf}

@app.post("/api/auth/login")
def login(body:Credentials,request:Request,response:Response):
    rate_limit(request)
    with connect() as db:
        row=db.execute("SELECT id,username,password_hash FROM users WHERE username=?",(body.username,)).fetchone()
        valid=verify_password(body.password,row["password_hash"] if row else DUMMY_HASH)
        if not row or not valid: raise HTTPException(401,"Username or password is incorrect.")
        csrf=issue_session(db,row["id"],response,request)
    return {"username":row["username"],"csrf":csrf}

@app.get("/api/auth/me")
def me(user=Depends(current_user)):
    return {k:user[k] for k in ("username","csrf")}

@app.put("/api/auth/password")
def change_password(body:PasswordChange,request:Request,response:Response,user=Depends(current_user)):
    rate_limit(request)
    with connect() as db:
        row=db.execute("SELECT password_hash FROM users WHERE id=?",(user["id"],)).fetchone()
    if not row or not verify_password(body.current_password,row["password_hash"]):
        raise HTTPException(403,"Current password is incorrect.")
    password=hash_password(body.new_password)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        result=db.execute("UPDATE users SET password_hash=? WHERE id=? AND password_hash=?",(password,user["id"],row["password_hash"]))
        if result.rowcount != 1: raise HTTPException(409,"Your password has already changed. Sign in again.")
        db.execute("DELETE FROM sessions WHERE user_id=?",(user["id"],))
        csrf=issue_session(db,user["id"],response,request)
    return {"username":user["username"],"csrf":csrf}

@app.post("/api/auth/logout")
def logout(request:Request,response:Response,user=Depends(current_user)):
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE token_hash=?",(digest(request.cookies[COOKIE]),))
    response.delete_cookie(COOKIE,path="/",secure=os.getenv("GULLAK_SECURE_COOKIE","0")=="1",httponly=True,samesite="strict")
    return {"ok":True}

def get_accounts(db,uid):
    return rows(db,"SELECT id,name,kind,balance,credit_limit,due,due_date,as_of,version FROM accounts WHERE user_id=? ORDER BY id",(uid,))

def get_scores(db,uid):
    return rows(db,"SELECT id,bureau,score,observed_on FROM scores WHERE user_id=? ORDER BY observed_on,id",(uid,))

def get_payments(db,uid,limit=False):
    sql="SELECT id,account_id,account_name,paid_on,amount FROM payments WHERE user_id=? ORDER BY paid_on DESC,id DESC"
    if limit: sql+=" LIMIT 100"
    return rows(db,sql,(uid,))

@app.get("/api/dashboard")
def dashboard(user=Depends(current_user)):
    uid=user["id"]
    with connect() as db:
        db.execute("BEGIN")
        accounts=get_accounts(db,uid); scores=get_scores(db,uid); payments=get_payments(db,uid,True)
        count=db.execute("SELECT COUNT(*) FROM payments WHERE user_id=?",(uid,)).fetchone()[0]
    stats=overview(accounts)
    return {"accounts":accounts,"scores":scores,"payments":payments,"payment_count":count,"stats":stats,
            "actions":actions(accounts,stats,scores,user["review_date"]),
            "preferences":{"budget":user["budget"],"target":user["target"],"review_date":user["review_date"]},
            "today":india_today().isoformat(),
            "saved_plan":make_plan(accounts,user["budget"],user["target"]) if user["budget"] is not None else None}

def iso(value):
    return value.isoformat() if value is not None else None

def account_values(body):
    return (body.name,body.kind,body.balance,body.credit_limit,body.due,iso(body.due_date),iso(body.as_of))

@app.post("/api/accounts",status_code=201)
def create_account(body:Account,user=Depends(current_user)):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT COUNT(*) FROM accounts WHERE user_id=?",(user["id"],)).fetchone()[0]>=100:
            raise HTTPException(409,"You can keep up to 100 credit accounts.")
        aid=db.execute("INSERT INTO accounts(user_id,name,kind,balance,credit_limit,due,due_date,as_of) VALUES(?,?,?,?,?,?,?,?)",(user["id"],*account_values(body))).lastrowid
    return {"id":aid}

def owned(db,aid,uid):
    row=db.execute("SELECT * FROM accounts WHERE id=? AND user_id=?",(aid,uid)).fetchone()
    if row is None: raise HTTPException(404,"Account not found.")
    return row

@app.put("/api/accounts/{aid}")
def edit_account(aid:int,body:AccountEdit,user=Depends(current_user)):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row=owned(db,aid,user["id"])
        if row["version"]!=body.version: raise HTTPException(409,"This account has changed. Reload it before saving.")
        if body.as_of.isoformat()<row["as_of"]: raise HTTPException(422,"Balance date cannot precede the existing snapshot.")
        db.execute("UPDATE accounts SET name=?,kind=?,balance=?,credit_limit=?,due=?,due_date=?,as_of=?,version=version+1 WHERE id=? AND user_id=?",(*account_values(body),aid,user["id"]))
    return {"ok":True}

@app.delete("/api/accounts/{aid}")
def delete_credit_account(aid:int,user=Depends(current_user)):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        owned(db,aid,user["id"])
        db.execute("DELETE FROM accounts WHERE id=? AND user_id=?",(aid,user["id"]))
    return {"ok":True}

@app.post("/api/accounts/{aid}/payments",status_code=201)
def payment(aid:int,body:Payment,user=Depends(current_user)):
    uid=user["id"]
    fingerprint=hashlib.sha256((str(aid)+":"+body.model_dump_json()).encode()).hexdigest()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        previous=db.execute("SELECT id,request_hash FROM payments WHERE user_id=? AND request_key=?",(uid,body.request_key)).fetchone()
        if previous:
            if previous["request_hash"]!=fingerprint: raise HTTPException(409,"This payment key was used with different details.")
            return {"id":previous["id"],"replayed":True}
        row=owned(db,aid,uid)
        if row["version"]!=body.version: raise HTTPException(409,"Account changed. Reload before recording payment.")
        if body.as_of.isoformat()<row["as_of"]: raise HTTPException(422,"Balance date cannot precede the existing snapshot.")
        if row["kind"]=="card" and body.due>body.balance: raise HTTPException(422,"Remaining card dues cannot exceed the outstanding balance.")
        pid=db.execute("INSERT INTO payments(user_id,account_id,account_name,paid_on,amount,request_key,request_hash) VALUES(?,?,?,?,?,?,?)",
            (uid,aid,row["name"],iso(body.paid_on),body.amount,body.request_key,fingerprint)).lastrowid
        db.execute("UPDATE accounts SET balance=?,due=?,due_date=?,as_of=?,version=version+1 WHERE id=? AND user_id=?",
            (body.balance,body.due,iso(body.due_date),iso(body.as_of),aid,uid))
    return {"id":pid,"replayed":False}

@app.delete("/api/payments/{pid}")
def remove_payment(pid:int,user=Depends(current_user)):
    with connect() as db:
        result=db.execute("DELETE FROM payments WHERE id=? AND user_id=?",(pid,user["id"]))
        if result.rowcount != 1: raise HTTPException(404,"Repayment record not found.")
    return {"ok":True}

@app.post("/api/scores",status_code=201)
def add_score(body:Score,user=Depends(current_user)):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        count=db.execute("SELECT COUNT(*) FROM scores WHERE user_id=?",(user["id"],)).fetchone()[0]
        if count>=1000: raise HTTPException(409,"Remove older records before adding another score.")
        try:
            sid=db.execute("INSERT INTO scores(user_id,bureau,score,observed_on) VALUES(?,?,?,?)",(user["id"],body.bureau,body.score,iso(body.observed_on))).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(409,"A score from this bureau already exists on that date. Remove it first if you need to correct it.")
    return {"id":sid}

@app.delete("/api/scores/{sid}")
def delete_score(sid:int,user=Depends(current_user)):
    with connect() as db:
        res=db.execute("DELETE FROM scores WHERE id=? AND user_id=?",(sid,user["id"]))
        if res.rowcount!=1: raise HTTPException(404,"Score record not found.")
    return {"ok":True}

@app.post("/api/plan")
def preview_plan(body:Plan,user=Depends(current_user)):
    with connect() as db: accounts=get_accounts(db,user["id"])
    return make_plan(accounts,body.budget,body.target)

@app.put("/api/plan")
def save_plan(body:Plan,user=Depends(current_user)):
    with connect() as db:
        db.execute("UPDATE users SET budget=?,target=? WHERE id=?",(body.budget,body.target,user["id"]))
        accounts=get_accounts(db,user["id"])
    return make_plan(accounts,body.budget,body.target)

@app.put("/api/review")
def set_review(body:Review,user=Depends(current_user)):
    with connect() as db:
        db.execute("UPDATE users SET review_date=? WHERE id=?",(iso(body.review_date),user["id"]))
    return {"ok":True}

@app.get("/api/export")
def export(user=Depends(current_user)):
    with connect() as db:
        db.execute("BEGIN")
        data={"username":user["username"],"exported_at":datetime.now(timezone.utc).isoformat(),"currency":"INR","money_unit":"paise",
              "accounts":get_accounts(db,user["id"]),"scores":get_scores(db,user["id"]),"payments":get_payments(db,user["id"]),
              "preferences":{k:user[k] for k in ("budget","target","review_date")}}
    return JSONResponse(data,headers={"Content-Disposition":'attachment; filename="gullak-data.json"'})

@app.delete("/api/profile")
def delete_profile(body:DeleteAccount,request:Request,response:Response,user=Depends(current_user)):
    rate_limit(request)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT password_hash FROM users WHERE id=?",(user["id"],)).fetchone()
        if not row or not verify_password(body.password,row["password_hash"]): raise HTTPException(403,"Password is incorrect.")
        db.execute("DELETE FROM users WHERE id=?",(user["id"],))
    response.delete_cookie(COOKIE,path="/",secure=os.getenv("GULLAK_SECURE_COOKIE","0")=="1",httponly=True,samesite="strict")
    return {"ok":True}

@app.get("/",include_in_schema=False)
def index():
    return FileResponse(STATIC/"index.html")

app.mount("/static",StaticFiles(directory=STATIC),name="static")
