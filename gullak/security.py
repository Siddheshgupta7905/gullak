import hashlib
import hmac
import os
import secrets
import time
from fastapi import HTTPException, Request
from .db import connect

SESSION_TTL = 7*24*60*60
COOKIE = "gullak_session"

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def hash_password(password):
    salt=secrets.token_bytes(16)
    key=hashlib.scrypt(password.encode(),salt=salt,n=2**15,r=8,p=1,dklen=32,maxmem=64*1024*1024)
    return salt.hex()+":"+key.hex()

def verify_password(password, stored):
    try:
        salt,expected=stored.split(":")
        actual=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=2**15,r=8,p=1,dklen=32,maxmem=64*1024*1024)
        return hmac.compare_digest(actual.hex(),expected)
    except (ValueError,TypeError):
        return False

# Perform the same KDF for unknown users without storing a fake user.
DUMMY_HASH="00"*16+":"+"00"*32

def rate_limit(request):
    # Use the trusted ASGI peer address, not untrusted forwarded headers.
    ip=request.client.host if request.client else "unknown"
    bucket=digest(ip)
    now=int(time.time())
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM auth_attempts WHERE start < ?",(now-3600,))
        row=db.execute("SELECT count,start FROM auth_attempts WHERE bucket=?",(bucket,)).fetchone()
        if row and row["start"]>now-900 and row["count"]>=15:
            raise HTTPException(429,"Too many authentication attempts. Try again in 15 minutes.")
        if not row or row["start"]<=now-900:
            db.execute("INSERT INTO auth_attempts VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET count=1,start=excluded.start",(bucket,now))
        else:
            db.execute("UPDATE auth_attempts SET count=count+1 WHERE bucket=?",(bucket,))

def issue_session(db,user_id,response,request):
    token=secrets.token_urlsafe(32); csrf=secrets.token_urlsafe(32)
    now=int(time.time())
    db.execute("DELETE FROM sessions WHERE expires<=?",(now,))
    if old:=request.cookies.get(COOKIE):
        db.execute("DELETE FROM sessions WHERE token_hash=?",(digest(old),))
    db.execute("INSERT INTO sessions VALUES(?,?,?,?)",(digest(token),user_id,csrf,now+SESSION_TTL))
    response.set_cookie(COOKIE,token,max_age=SESSION_TTL,httponly=True,
        secure=os.getenv("GULLAK_SECURE_COOKIE","0")=="1",samesite="strict",path="/")
    return csrf

def current_user(request:Request):
    token=request.cookies.get(COOKIE,"")
    if not token or len(token)>100: raise HTTPException(401,"Sign in to continue.")
    with connect() as db:
        row=db.execute("SELECT u.id,u.username,u.review_date,u.budget,u.target,s.csrf FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?",(digest(token),int(time.time()))).fetchone()
    if row is None: raise HTTPException(401,"Sign in to continue.")
    user=dict(row)
    if request.method not in ("GET","HEAD","OPTIONS"):
        if not hmac.compare_digest(request.headers.get("X-CSRF-Token","").encode(),user["csrf"].encode()):
            raise HTTPException(403,"Session verification failed. Reload and try again.")
    return user
