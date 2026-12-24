import secrets, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, r"d:\Malar Projects\DBCON\backend")
from app.core.security import hash_password
from app.db.app_db import SessionLocal
from app.db.models import Role, User, UserSession

uname = "vid_bill_tmp"
pwd = f"Vid!{secrets.token_urlsafe(12)}9A"
with SessionLocal() as db:
    sa_role = db.query(Role).filter(Role.code == "SUPER_ADMIN").first()
    old = db.query(User).filter(User.username == uname).first()
    if old:
        db.query(UserSession).filter(UserSession.user_id == old.id).delete()
        db.delete(old)
        db.commit()
    db.add(User(username=uname, email="vb@malarsilks.local", full_name="Demo", password_hash=hash_password(pwd), role_id=sa_role.id, is_active=True, all_branches=True))
    db.commit()

try:
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=1.2)
        page = ctx.new_page()
        page.goto("http://127.0.0.1:3000/login", wait_until="networkidle")
        page.fill("#identifier", uname)
        page.fill("#password", pwd)
        page.click('button[type="submit"]')
        page.wait_for_url("**/dashboard", timeout=15000)
        page.goto("http://127.0.0.1:3000/bills", wait_until="networkidle")
        page.wait_for_selector('button:has-text("View / PDF")', timeout=25000)
        page.locator('button:has-text("View / PDF")').first.click()
        page.wait_for_selector("text=GRAND TOTAL", timeout=35000)
        page.wait_for_timeout(700)
        page.screenshot(path=r"d:\Malar Projects\DBCON\docs\video_build\shots\09_bills_pdf.png")
        print("Recaptured loaded 09_bills_pdf.png OK")
        b.close()
finally:
    with SessionLocal() as db:
        u = db.query(User).filter(User.username == uname).first()
        if u:
            db.query(UserSession).filter(UserSession.user_id == u.id).delete()
            db.delete(u)
            db.commit()
    print("Cleaned up vid_bill_tmp")
