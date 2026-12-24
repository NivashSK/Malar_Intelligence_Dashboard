"""Capture crisp 1920x1080 screenshots of the live Malar Silks portal using Playwright Chrome.

Uses an ephemeral temp Super Admin account that is deleted immediately in `finally:`.
"""

from __future__ import annotations

import secrets
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = Path(__file__).resolve().parent / "shots"
OUT_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "backend"))

from app.core.security import hash_password
from app.db.app_db import SessionLocal
from app.db.models import Role, User, UserSession

BASE = "http://127.0.0.1:3000"


def wait_settled(page, ms: int = 1800) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    page.wait_for_timeout(ms)


def main() -> None:
    uname = "vid_capture_tmp"
    pwd = f"Vid!{secrets.token_urlsafe(12)}9A"

    with SessionLocal() as db:
        sa_role = db.query(Role).filter(Role.code == "SUPER_ADMIN").first()
        old = db.query(User).filter(User.username == uname).first()
        if old:
            db.query(UserSession).filter(UserSession.user_id == old.id).delete()
            db.delete(old)
            db.commit()
        db.add(
            User(
                username=uname,
                email="vid_tmp@malarsilks.local",
                full_name="Marketing Demo Admin",
                password_hash=hash_password(pwd),
                role_id=sa_role.id,
                is_active=True,
                all_branches=True,
            )
        )
        db.commit()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            ctx = browser.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=1.2)
            page = ctx.new_page()

            # 1. Login page
            page.goto(f"{BASE}/login", wait_until="networkidle")
            page.wait_for_timeout(700)
            page.screenshot(path=str(OUT_DIR / "01_login.png"))
            print("Saved 01_login.png")

            # Sign in
            page.fill("#identifier", uname)
            page.fill("#password", pwd)
            page.click("button[type='submit']")
            page.wait_for_url("**/dashboard", timeout=15000)
            wait_settled(page, 2200)

            # 2. Dashboard top
            page.screenshot(path=str(OUT_DIR / "02_dashboard.png"))
            print("Saved 02_dashboard.png")

            # 3. Dashboard lower fold (showrooms, top products, recent tx)
            page.evaluate("window.scrollTo(0, 680)")
            page.wait_for_timeout(800)
            page.screenshot(path=str(OUT_DIR / "03_dashboard_lower.png"))
            print("Saved 03_dashboard_lower.png")

            # 4. Hover-expanded sidebar
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(500)
            page.mouse.move(28, 300)
            page.wait_for_timeout(600)
            page.screenshot(path=str(OUT_DIR / "04_sidebar_hover.png"))
            print("Saved 04_sidebar_hover.png")
            page.mouse.move(900, 300)
            page.wait_for_timeout(400)

            # 5. Sales Intelligence (Monthly)
            page.goto(f"{BASE}/sales", wait_until="networkidle")
            wait_settled(page, 1800)
            page.screenshot(path=str(OUT_DIR / "05_sales.png"))
            print("Saved 05_sales.png")

            # 6. Business Comparisons (Indian FY)
            page.goto(f"{BASE}/comparisons", wait_until="networkidle")
            wait_settled(page, 1800)
            page.screenshot(path=str(OUT_DIR / "06_comparisons.png"))
            print("Saved 06_comparisons.png")

            # 7. Inventory & Stock Flow
            page.goto(f"{BASE}/inventory", wait_until="networkidle")
            wait_settled(page, 1800)
            page.screenshot(path=str(OUT_DIR / "07_inventory.png"))
            print("Saved 07_inventory.png")

            # 8. Customer Intelligence (select Repeat Buyers for marketing)
            page.goto(f"{BASE}/customers", wait_until="networkidle")
            wait_settled(page, 1500)
            try:
                page.select_option("select", "REPEAT")
                wait_settled(page, 1600)
            except Exception:
                pass
            page.screenshot(path=str(OUT_DIR / "08_customers.png"))
            print("Saved 08_customers.png")

            # 9. Bills & Branded Duplicate Copy Modal
            page.goto(f"{BASE}/bills", wait_until="networkidle")
            wait_settled(page, 2200)
            try:
                page.locator("button:has-text('View / PDF'), button:has-text('View')").first.click()
                page.wait_for_timeout(2000)
            except Exception as e:
                print("Bill modal open warning:", e)
            page.screenshot(path=str(OUT_DIR / "09_bills_pdf.png"))
            print("Saved 09_bills_pdf.png")

            # 10. Audit Logs
            page.goto(f"{BASE}/audit-logs", wait_until="networkidle")
            wait_settled(page, 1500)
            page.screenshot(path=str(OUT_DIR / "10_audit_logs.png"))
            print("Saved 10_audit_logs.png")

            browser.close()
    finally:
        with SessionLocal() as db:
            u = db.query(User).filter(User.username == uname).first()
            if u:
                db.query(UserSession).filter(UserSession.user_id == u.id).delete()
                db.delete(u)
                db.commit()
        print("Cleaned up ephemeral capture account.")


if __name__ == "__main__":
    main()
