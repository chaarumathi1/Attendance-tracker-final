import re
import bcrypt
from datetime import datetime, timedelta
from typing import Optional, Tuple
import logging
import gspread
import time
from functools import lru_cache
from google.oauth2.service_account import Credentials
import os

users_ws = None
attendance_ws = None


import json, time

try:
    import redis as _redis
except Exception:
    _redis = None

import logging
import os
import threading


REDIS_TTL = int(os.getenv("REDIS_TTL", "300"))
USERS_KEY = "attendance:users"



def ensure_sheets_ready():
    
    global users_ws, attendance_ws

    try:

        if users_ws is not None and attendance_ws is not None:
            return True

        
        creds = load_gcp_credentials()
        if not creds:
            logging.error("ensure_sheets_ready: No credentials available")
            return False

        
        client = gspread.authorize(creds)

        
        sheet_id = os.getenv("SHEET_ID")
        if not sheet_id:
            logging.error("SHEET_ID env var missing")
            return False

        sh = client.open_by_key(sheet_id)

        
        users_ws = sh.worksheet("Users")
        attendance_ws = sh.worksheet("Attendance")

        logging.info("ensure_sheets_ready: Sheets initialized")
        return True

    except Exception:
        logging.exception("ensure_sheets_ready failed")
        return False





def load_gcp_credentials():
    
    secret_json = os.getenv("GOOGLE_CREDENTIALS_JSON")

    if not secret_json:
        logging.error("GOOGLE_CREDENTIALS_JSON environment variable is missing!")
        return None

    try:
        data = json.loads(secret_json)

        scopes = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive"
        ]

        creds = Credentials.from_service_account_info(data, scopes=scopes)
        logging.info("Google credentials loaded from SECRET MANAGER env var")
        return creds

    except Exception as e:
        logging.exception(f"Failed to load credentials from env: {e}")
        return None




redis_client = None  

REDIS_URL = os.getenv("REDIS_URL")


if _redis and REDIS_URL:
    try:
        rc = _redis.Redis.from_url(REDIS_URL, decode_responses=True)
        rc.ping()
        redis_client = rc
        logging.info(f"Connected to Redis at {REDIS_URL}")
    except Exception:
        logging.exception("Could not connect to Redis → using sheet only")
else:
    
    logging.info("REDIS_URL not set → Redis caching disabled (Cloud Run safe)")






def refresh_users_cache(force=False):
    ensure_sheets_ready()

    try:
        if not users_ws:
            logging.warning("refresh_users_cache: users_ws missing")
            return False

        
        if redis_client is None:
            try:
                rows = users_ws.get_all_records() or []
                logging.info(f"[SHEET] refresh_users_cache read {len(rows)} rows (no redis)")
                return True
            except Exception:
                logging.exception("refresh_users_cache (sheet-only) failed")
                return False

        if not force:
            ttl = redis_client.ttl(USERS_KEY)
            if ttl and ttl > 0:
                return True

        rows = users_ws.get_all_records() or []
        data = {"_ts": time.time(), "rows": rows}

        redis_client.setex(USERS_KEY, REDIS_TTL, json.dumps(data))
        logging.info(f"[REDIS] refreshed users cache with {len(rows)} rows")
        return True

    except Exception:
        logging.exception("refresh_users_cache failed")
        return False


def get_cached_users(force_refresh=False):
    ensure_sheets_ready()

    try:
        if redis_client is None:
            try:
                if users_ws:
                    return users_ws.get_all_records() or []
            except Exception:
                logging.exception("get_cached_users (sheet-only) failed")
            return []

        if force_refresh:
            refresh_users_cache(force=True)

        raw = redis_client.get(USERS_KEY)

        if raw:
            try:
                parsed = json.loads(raw)
                return parsed.get("rows", [])
            except Exception:
                logging.exception("failed to parse redis data")

        if users_ws:
            rows = users_ws.get_all_records() or []
            try:
                redis_client.setex(USERS_KEY, REDIS_TTL, json.dumps({"_ts": time.time(), "rows": rows}))
            except Exception:
                logging.exception("failed to write users cache to redis")
            return rows

    except Exception:
        logging.exception("get_cached_users failed")

    return []






EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize(s):
    
    if s is None:
        return ""
    return str(s).strip()


def is_valid_email(email: str) -> bool:
    
    e = normalize(email).lower()
    return bool(EMAIL_RE.match(e))



def hash_password(pw: str) -> str:
    
    return bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def check_password(plain: str, hashed: str) -> bool:
    
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False

def get_recent_for_user(user_id, limit=5):
    ensure_sheets_ready()
    
    out = []
    if attendance_ws is None:
        return out

    try:
        
        rows = attendance_ws.get_all_records()
       
        id_keys = ("ID", "UserID", "User Id", "user_id", "User")
        date_keys = ("Date", "date", "Day", "day")
        status_keys = ("Status", "status", "State")

       
        for r in reversed(rows):
            
            rid = None
            for k in id_keys:
                if k in r and r.get(k) not in (None, ""):
                    rid = str(r.get(k)).strip()
                    break
            if rid is None or str(rid) != str(user_id):
                continue

            
            date_raw = None
            for k in date_keys:
                if k in r and r.get(k) not in (None, ""):
                    date_raw = str(r.get(k)).strip()
                    break
            if not date_raw:
                continue

            
            parsed = None
            try:
                parsed = datetime.fromisoformat(date_raw)
            except Exception:
                try:
                    parsed = datetime.strptime(date_raw, "%Y-%m-%d")
                except Exception:
                    
                    parsed = None

            date_str = parsed.strftime("%Y-%m-%d") if parsed else date_raw

            
            status = "Present"
            for k in status_keys:
                if k in r and r.get(k) not in (None, ""):
                    status = str(r.get(k)).strip()
                    break

            out.append({"Date": date_str, "Status": status})
            if len(out) >= limit:
                break
    except Exception:
        
        pass

    return out


def get_days_map_for_user(user_id, year=None, month=None):
    ensure_sheets_ready()
    out = {}
    if attendance_ws is None:
        return out

    try:
        rows = attendance_ws.get_all_records()

        id_keys = ("ID", "UserID", "User Id", "user_id", "User")
        date_keys = ("Date", "date", "Day", "day")
        status_keys = ("Status", "status", "Attendance", "attendance")

        for r in rows:

            
            rid = None
            for k in id_keys:
                if k in r and r.get(k) not in (None, ""):
                    rid = str(r.get(k)).strip()
                    break

            if rid is None or str(rid) != str(user_id):
                continue

            
            dt_raw = None
            for k in date_keys:
                if k in r and r.get(k) not in (None, ""):
                    dt_raw = str(r.get(k)).strip()
                    break

            if not dt_raw:
                continue

            
            parsed = None
            try:
                parsed = datetime.fromisoformat(dt_raw).date()
            except Exception:
                try:
                    parsed = datetime.strptime(dt_raw, "%Y-%m-%d").date()
                except Exception:
                    parsed = None

            if not parsed:
                continue

            
            status = ""
            for k in status_keys:
                status = str(r.get(k, "")).strip().lower()
                if status:
                    break  

            
            if year and month:
                if parsed.year == int(year) and parsed.month == int(month):
                    out[str(parsed.day)] = status
            else:
                out[parsed.isoformat()] = status

    except Exception:
        pass

    return out



def get_calendar_for_user(user_id, year, month):
    ensure_sheets_ready()
    
    from datetime import datetime, timedelta

    try:
        records = attendance_ws.get_all_records()
        logging.info(f"get_calendar_for_user: read {len(records)} records")

        days_map = {}
        date_formats = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d"]

        for r in records:
            uid = str(r.get("ID") or r.get("UserID") or r.get("User Id") or r.get("user_id") or "").strip()
            if uid != str(user_id):
                continue

            dt_raw = str(r.get("Date") or r.get("date") or r.get("Day") or r.get("day") or "").strip()
            if not dt_raw:
                continue

            
            parsed = None
            for fmt in date_formats:
                try:
                    parsed = datetime.strptime(dt_raw, fmt)
                    break
                except Exception:
                    continue
            if not parsed:
                continue

            
            parsed_ist = parsed + timedelta(hours=5, minutes=30)
            if parsed_ist.year == year and parsed_ist.month == month:
                d_str = parsed_ist.strftime("%Y-%m-%d")
                days_map[d_str] = True

        logging.info(f"get_calendar_for_user: returning days_map={days_map}")
        return days_map

    except Exception as e:
        logging.exception(f"get_calendar_for_user failed for user {user_id}: {e}")
        
    
        return {} 




def find_user_by_id(user_id: str) -> Optional[dict]:
    ensure_sheets_ready()
    
    uid = normalize(user_id)
    if not uid or users_ws is None:
        return None

    pid = os.getpid()
    try:
        
        all_rows = get_cached_users()
        if not all_rows:
            
            logging.info(f"PID {pid} find_user_by_id: cache empty, forcing refresh")
            refresh_users_cache(force=True)
            all_rows = get_cached_users()

        if all_rows:
           
            headers = users_ws.row_values(1) if users_ws else []
            for idx, row in enumerate(all_rows, start=2):
                if normalize(row.get("ID", "")) == uid:
                    
                    data = row.copy()
                    data["_row"] = idx
                    logging.info(f"PID {pid} find_user_by_id: found in cache id={uid}")
                    return data

        
        logging.info(f"PID {pid} find_user_by_id: not in cache, doing direct sheet read for id={uid}")
        try:
            records = users_ws.get_all_records() or []
            for idx, row in enumerate(records, start=2):
                if normalize(row.get("ID", "")) == uid:
                    data = row.copy()
                    data["_row"] = idx
                    
                    try:
                        refresh_users_cache(force=True)
                    except Exception:
                        logging.exception("refresh_users_cache failed after direct read")
                    logging.info(f"PID {pid} find_user_by_id: found by direct read id={uid}")
                    return data
        except Exception as ex:
            logging.exception(f"PID {pid} find_user_by_id fallback failed: {ex}")
            return None

    except Exception as e:
        logging.exception(f"PID {pid} find_user_by_id failed: {e}")
        return None

    return None



def find_user_by_email(email: str) -> Optional[dict]:
    ensure_sheets_ready()
    
    e = normalize(email).lower()
    if not e or users_ws is None:
        return None

    pid = os.getpid()
    try:
        
        all_rows = get_cached_users()
        if not all_rows:
            logging.info(f"PID {pid} find_user_by_email: cache empty, forcing refresh")
            refresh_users_cache(force=True)
            all_rows = get_cached_users()

        if all_rows:
            headers = users_ws.row_values(1) if users_ws else []
            for idx, row in enumerate(all_rows, start=2):
                email_val = row.get("Email", "")
                if normalize(email_val).lower() == e:
                    data = row.copy()
                    data["_row"] = idx
                    logging.info(f"PID {pid} find_user_by_email: found in cache email={e}")
                    return data

        
        logging.info(f"PID {pid} find_user_by_email: not in cache, doing direct sheet read for email={e}")
        try:
            records = users_ws.get_all_records() or []
            for idx, row in enumerate(records, start=2):
                if normalize(row.get("Email", "")).lower() == e:
                    data = row.copy()
                    data["_row"] = idx
                    try:
                        refresh_users_cache(force=True)
                    except Exception:
                        logging.exception("refresh_users_cache failed after direct read")
                    logging.info(f"PID {pid} find_user_by_email: found by direct read email={e}")
                    return data
        except Exception as ex:
            logging.exception(f"PID {pid} find_user_by_email fallback failed: {ex}")
            return None

    except Exception as e:
        logging.exception(f"PID {pid} find_user_by_email failed: {e}")
        return None

    return None



def update_user_password(email, new_password):
    ensure_sheets_ready()
    
    try:
        if not users_ws:
            print(" users_ws not connected.")
            return False

        hashed_pw = hash_password(new_password)
        records = users_ws.get_all_records()
        for i, user in enumerate(records, start=2):  
            if str(user.get("Email", "")).lower() == email.lower():
                users_ws.update_acell(f"D{i}", hashed_pw)
                try:
                    refresh_users_cache(force=True)
                except Exception:
                    logging.exception("update_user_password: refresh failed")
                return True
        return False
    except Exception as e:
        print(f"Error updating password for {email}: {e}")
        return False
    
def connect_to_gsheet():
    
    try:
        creds = load_gcp_credentials()
        if not creds:
            logging.error("connect_to_gsheet: No credentials loaded")
            return None

        client = gspread.authorize(creds)

        sheet_id = os.getenv("SHEET_ID")
        if not sheet_id:
            logging.error("connect_to_gsheet: SHEET_ID missing in environment")
            return None

        
        sh = client.open_by_key(sheet_id)
        return sh

    except Exception as e:
        logging.exception(f"connect_to_gsheet failed: {e}")
        return None




def mark_attendance(user_id, today=None, now=None):
    ensure_sheets_ready()
    
    try:
        if attendance_ws is None:
            logging.error("mark_attendance: attendance_ws not connected")
            return False, "Attendance service not available."

        
        now_utc = datetime.utcnow()
        now_ist = now_utc + timedelta(hours=5, minutes=30)
        today = now_ist.date()
        today_str = today.strftime("%Y-%m-%d")

        logging.info(f"mark_attendance[FIXED]: user={user_id} today={today_str} now_ist={now_ist.isoformat()}")

        records = attendance_ws.get_all_records()
        logging.info(f"mark_attendance: read {len(records)} records")

        user_id_keys = ("ID", "UserID", "User Id", "user_id", "User")
        date_keys = ("Date", "date", "Day", "day")
        date_formats = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d"]

        def parse_date_str(dt_str):
            if not dt_str:
                return None
            dt_str = str(dt_str).strip()
            try:
                return datetime.fromisoformat(dt_str).date()
            except Exception:
                pass
            for fmt in date_formats:
                try:
                    return datetime.strptime(dt_str, fmt).date()
                except Exception:
                    continue
            return None

        
        for i, r in enumerate(records):
            uid = next((str(r.get(k)).strip() for k in user_id_keys if k in r and r.get(k)), None)
            dt_raw = next((r.get(k) for k in date_keys if k in r and r.get(k)), None)
            if not uid or not dt_raw:
                continue
            parsed = parse_date_str(dt_raw)
            if parsed and parsed.isoformat() == today_str and str(uid) == str(user_id):
                logging.info(f"Duplicate -> {uid} {parsed.isoformat()}")
                return False, "Attendance already marked for today."

        
        attendance_ws.append_row([str(user_id), f"'{today_str}", "Present"], value_input_option="USER_ENTERED")
        logging.info(f" Attendance marked successfully for {user_id} on {today_str}")
        return True, "Attendance marked successfully."

    except Exception as e:
        logging.exception(f"mark_attendance failed for user {user_id}: {e}")
        return False, str(e)


def get_aggregated_attendance():
    ensure_sheets_ready()
    
    try:
        if not attendance_ws:
            return []

        records = attendance_ws.get_all_records()
        summary = {}
        for rec in records:
            
            user = rec.get("user_id") or rec.get("User") or rec.get("ID")
            status = rec.get("Status")

            if user and status == "Present":
                summary[user] = summary.get(user, 0) + 1

        
        return [{"user_id": u, "Days_Present": c} for u, c in summary.items()]

    except Exception as e:
        print(f"Error aggregating attendance: {e}")
        return []



def get_raw_attendance_records():
    ensure_sheets_ready()
   
    try:
        if not attendance_ws:
            return []
        return attendance_ws.get_all_records()
    except Exception as e:
        print(f"Error fetching raw attendance: {e}")
        return []


def register_user(user_id: str, name: str, email: str, plain_pw: str, is_admin: bool = False) -> Tuple[bool, str]:
    ensure_sheets_ready()
    
    if not user_id:
        return False, "User ID is required"
    if not name:
        return False, "Name is required"
    if not email or not is_valid_email(email):
        return False, "Invalid or missing email"
    if not plain_pw:
        return False, "Password is required"
    if users_ws is None:
        return False, "Google Sheets not configured"

    
    if find_user_by_id(user_id):
        ensure_sheets_ready()
        return False, "User ID already registered"
    if find_user_by_email(email):
        return False, "Email already registered"

    hashed = hash_password(plain_pw)
    admin_flag = "True" if is_admin else "False"

    try:
        users_ws.append_row([user_id, name, email, hashed, admin_flag])
        refresh_users_cache(force=True)
    except Exception as e:
        return False, f"Sheet append error: {e}"

    return True, "Registration successful"



def approve_admin_user(email: str) -> bool:
    ensure_sheets_ready()
    
    user = find_user_by_email(email)
    if not user or users_ws is None:
        return False

    row = user.get("_row")
    if not row:
        return False

    headers = users_ws.row_values(1)
    try:
        if "Is_Admin" in headers:
            col_index = headers.index("Is_Admin") + 1
            users_ws.update_cell(row, col_index, "True")
            refresh_users_cache(force=True)
            return True
    except Exception:
        return False
    return False


def approve_admin_by_email(email: str) -> bool:
    ensure_sheets_ready()
    
    if not email or users_ws is None:
        return False

    try:
        all_users = users_ws.get_all_records()
        for idx, user in enumerate(all_users, start=2):  
            if normalize(user.get("Email", "")).lower() == normalize(email).lower():
                headers = users_ws.row_values(1)
                if "Is_Admin" in headers:
                    col_index = headers.index("Is_Admin") + 1
                    users_ws.update_cell(idx, col_index, "TRUE")
                    refresh_users_cache(force=True)
                    print(f"[INFO] Approved admin for {email}")
                    return True
        print(f"[WARN] No user found with email {email}")
        return False
    except Exception as e:
        print(f"[ERROR] approve_admin_by_email failed: {e}")
        return False


def is_admin_approved(email: str) -> bool:
    ensure_sheets_ready()
    
    user = find_user_by_email(email)
    if not user:
        return False
    return str(user.get("Is_Admin", "")).lower() in ("true", "1", "yes")



def authenticate_user(email_or_id: str, password: str) -> Optional[dict]:
    ensure_sheets_ready()
    
    if not email_or_id or not password:
        return None

    user = find_user_by_email(email_or_id) or find_user_by_id(email_or_id)
    if not user:
        return None

    stored_hash = normalize(
        user.get("Hashed Password")
        or user.get("hashed password")
        or user.get("HashedPassword")
        or user.get("Hashed_Password")
        or ""
    )

    if not stored_hash or not check_password(password, stored_hash):
        return None

    u = {
        "id": normalize(user.get("ID", "")),
        "email": normalize(user.get("Email", "")),
        "name": normalize(user.get("Name", "")),
        "is_admin": str(
    user.get("Is_Admin")
    or user.get("is_admin")
    or user.get("admin")
    or ""
).lower() in ("true", "1", "yes"),

    }
    u["role"] = "admin" if u["is_admin"] else "user"
    return u



def get_user_dashboard_data(user_identifier: str) -> dict:
    ensure_sheets_ready()
    
    uid = normalize(user_identifier)
    user = find_user_by_email(uid) or find_user_by_id(uid)
    name = user.get("Name") if user else uid
    canonical_id = user.get("ID") if user else uid

    today = datetime.now()
    is_sunday = today.weekday() == 6
    punch_cutoff = "18:00"
    can_punch = not is_sunday

    monthly_present = 0
    yearly_present = 0
    recent = []

    if attendance_ws is not None:
        try:
            rows = attendance_ws.get_all_records()
            for r in rows:
                r_id = normalize(r.get("ID", ""))
                if r_id != str(canonical_id):
                    continue

                date_str = normalize(r.get("Date") or r.get("Day") or "")
                try:
                    d = datetime.fromisoformat(date_str)
                except Exception:
                    try:
                        d = datetime.strptime(date_str, "%Y-%m-%d")
                    except Exception:
                        continue

                status = normalize(r.get("Status") or "Present").lower()
                if status != "present":
                    continue

                if d.year == today.year:
                    yearly_present += 1

                if d.year == today.year and d.month == today.month:
                    monthly_present += 1

                recent.append({
                    "Date": d.strftime("%Y-%m-%d"),
                    "Status": status.capitalize()
                })

            recent = sorted(recent, key=lambda x: x["Date"], reverse=True)[:8]

        except Exception as e:
            logging.exception(f"Error in get_user_dashboard_data: {e}")

    return {
        "name": name,
        "id": canonical_id,
        "can_punch": can_punch,
        "punch_cutoff": punch_cutoff,
        "is_sunday": is_sunday,
        "monthly_present": monthly_present,
        "yearly_present": yearly_present,
        "recent": recent,
    }
