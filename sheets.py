import os
import json
import gspread
from google.oauth2.service_account import Credentials


def _get_gspread_client():
    

    SCOPES = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]

    
    creds_json = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    if creds_json:
        try:
            data = json.loads(creds_json)
            creds = Credentials.from_service_account_info(data, scopes=SCOPES)
            print("[INFO] Loaded Google creds from GOOGLE_CREDENTIALS_JSON")
            return gspread.authorize(creds)
        except Exception as e:
            print("[ERROR] Failed to parse GOOGLE_CREDENTIALS_JSON:", e)

    
    creds_path = os.environ.get("GOOGLE_CREDS_PATH", "/run/secrets/service_account.json")

    if os.path.exists(creds_path):
        try:
            creds = Credentials.from_service_account_file(creds_path, scopes=SCOPES)
            print(f"[INFO] Loading Google creds from file: {creds_path}")
            return gspread.authorize(creds)
        except Exception as e:
            print("[ERROR] Failed to load service account file:", e)
            return None
    else:
        print(f"[ERROR] Credentials file not found at path: {creds_path}")
        return None



gc = _get_gspread_client()

SHEET_ID = "1Gp_Docab7V9D9YEvA0bTop0nR9mCLG3O6JCZC5tDwS8"

users_ws = None
attendance_ws = None

if gc:
    try:
        sh = gc.open_by_key(SHEET_ID)
        users_ws = sh.worksheet("Users")
        attendance_ws = sh.worksheet("Attendance")
        print("[INFO] Connected to Google Sheet successfully.")
    except Exception as e:
        print("[ERROR] Unable to open sheet or worksheets:", e)
else:
    print("[WARN] Google Sheets client not initialized — login will fail!")
