"""
VRR Parking - Daily Visitor Parking Registration Automation

Logs into app.vrrparking.com and submits a "Create Visitor Parking" request
using the details in config.json. Credentials come from environment
variables (VRR_EMAIL / VRR_PASSWORD), which are loaded from a local .env
file when running on your own machine, or from GitHub Actions Secrets
when running in CI.

Usage:
    python register_parking.py
    python register_parking.py --headed      # watch the browser (debugging)
    python register_parking.py --config other_config.json
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeoutError

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # dotenv is optional; in GitHub Actions env vars are already set
    pass

BASE_DIR = Path(__file__).resolve().parent
LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)

LOGIN_URL = "https://app.vrrparking.com/login"
VISITORS_URL = "https://app.vrrparking.com/visitors"


def log(msg: str) -> None:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {msg}")


def load_config(path: Path) -> dict:
    with open(path, "r") as f:
        return json.load(f)


def screenshot(page, name: str) -> None:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = LOGS_DIR / f"{ts}_{name}.png"
    try:
        page.screenshot(path=str(out), full_page=True)
        log(f"Saved screenshot: {out}")
    except Exception as e:
        log(f"Could not save screenshot: {e}")


def run(config: dict, headed: bool) -> bool:
    email = os.environ.get("VRR_EMAIL")
    password = os.environ.get("VRR_PASSWORD")

    if not email or not password:
        log("ERROR: VRR_EMAIL / VRR_PASSWORD not set. Create a .env file "
            "(see .env.example) or set them as environment variables / GitHub Secrets.")
        return False

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not headed)
        context = browser.new_context()
        page = context.new_page()

        try:
            # ---------- LOGIN ----------
            log("Navigating to login page...")
            page.goto(LOGIN_URL, wait_until="networkidle")

            page.get_by_placeholder("Enter your email").fill(email)
            page.get_by_placeholder("Enter your password").fill(password)
            page.get_by_role("button", name="Sign in").click()

            # Wait for the app to move us off the login page
            page.wait_for_url(lambda url: "login" not in url, timeout=20000)
            log("Logged in successfully.")

            # ---------- GO TO VISITOR PARKING ----------
            log("Navigating to visitor parking form...")
            page.goto(VISITORS_URL, wait_until="networkidle")

            # If landed on a dashboard instead, click the "Create a Visitor Parking" link/button
            if "visitors" not in page.url:
                page.get_by_text("Create a Visitor Parking", exact=False).click()
                page.wait_for_load_state("networkidle")

            # ---------- STEP 1: APARTMENT NAME ----------
            log(f"Entering apartment name: {config['apartment_search']}")
            apt_input = page.get_by_placeholder("Enter Apartment Name")
            apt_input.fill(config["apartment_search"])

            # Wait for an autocomplete dropdown option and select it
            try:
                option = page.get_by_role("option").first
                option.wait_for(timeout=8000)
                option.click()
                log("Selected apartment from dropdown.")
            except PWTimeoutError:
                log("No dropdown option appeared; assuming exact text match is fine.")

            # Click Next/Continue if a button is present
            for btn_name in ["Next", "Continue"]:
                btn = page.get_by_role("button", name=btn_name)
                if btn.count() > 0 and btn.first.is_visible():
                    btn.first.click()
                    log(f"Clicked '{btn_name}' button.")
                    break

            page.wait_for_selector("text=Step 2 of 2", timeout=15000)
            log("Reached Step 2 of 2.")

            # ---------- STEP 2: VEHICLE DETAILS ----------
            page.get_by_placeholder("E.G. XXXX").first.fill(config["license_plate"])
            page.get_by_placeholder("E.G. XXXX").nth(1).fill(config["license_plate"])
            page.get_by_placeholder("e.g. BMW").fill(config["vehicle_make"])
            page.get_by_placeholder("e.g. Model X").fill(config["vehicle_model"])

            # ---------- PERSONAL DETAILS ----------
            page.get_by_label("Resident name").fill(config["resident_name"])
            page.get_by_label("Unit Number").fill(config["unit_number"])

            # ---------- VISITOR DETAILS ----------
            visitor_section = page.get_by_placeholder("e.g. John")
            # There are two "e.g. John" placeholders (resident + visitor name);
            # target the one under "Visitor details" > "Name"
            page.get_by_label("Name", exact=True).fill(config["visitor_name"])

            if config.get("visitor_phone"):
                page.get_by_placeholder("e.g. (123) 456-7890").fill(config["visitor_phone"])

            page.get_by_placeholder("e.g. john.doe@email.com").fill(config["visitor_email"])

            screenshot(page, "before_submit")

            # ---------- SUBMIT ----------
            submit_btn = page.get_by_role("button", name="Submit request")
            submit_btn.wait_for(state="visible", timeout=10000)
            if submit_btn.is_disabled():
                log("Submit button is disabled - a required field may be missing.")
                screenshot(page, "submit_disabled")
                return False

            submit_btn.click()
            log("Clicked 'Submit request'.")

            # Wait for some confirmation - adjust text below once you see the real message
            page.wait_for_timeout(3000)
            screenshot(page, "after_submit")

            log("Registration flow completed. Check the screenshot to confirm success.")
            return True

        except Exception as e:
            log(f"ERROR during registration: {e}")
            screenshot(page, "error")
            return False

        finally:
            context.close()
            browser.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.json", help="Path to config JSON file")
    parser.add_argument("--headed", action="store_true", help="Run with a visible browser window")
    args = parser.parse_args()

    config_path = BASE_DIR / args.config
    if not config_path.exists():
        log(f"ERROR: config file not found at {config_path}")
        sys.exit(1)

    config = load_config(config_path)
    success = run(config, headed=args.headed)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
