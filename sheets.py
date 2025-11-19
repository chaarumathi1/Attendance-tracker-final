
import os
import json
import gspread



def _get_gspread_client():
    
    creds_json = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    try:
        if creds_json:
            creds = json.loads(creds_json)
            return gspread.service_account_from_dict(creds)
        else:
            creds_path = os.environ.get("GOOGLE_CREDS_PATH", "/app/service_account.json")
            if os.path.exists(creds_path):
                return gspread.service_account(filename=creds_path)
            else:
                print("[WARN] Google credentials file not found at:", creds_path)
                return None
    except Exception as e:
        print("[ERROR] Failed to initialize gspread client:", e)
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
    print("[WARN] Google Sheets client not initialized — using fallback mode.")


if __name__ == "__main__":
   
    if users_ws:
        print(" Users sheet rows:", len(users_ws.get_all_values()))
    else:
        print("  Users sheet not connected.")




