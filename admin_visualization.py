
import pandas as pd
import re
from oauth2client.service_account import ServiceAccountCredentials
import gspread

GS_CREDS_JSON = "service_account.json"
SHEET_NAME = "AttendanceTracker"
WORKSHEET_USERS = "Users"  
WORKSHEET_ATTEND = "Attendance"  

def get_gs_dataframe(sheet_name, worksheet_name):
    scope = ["https://www.googleapis.com/auth/spreadsheets","https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name(GS_CREDS_JSON, scope)
    client = gspread.authorize(creds)
    ws = client.open(sheet_name).worksheet(worksheet_name)
    data = ws.get_all_records()
    df = pd.DataFrame(data)
    return df


EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
ID_RE = re.compile(r"^[A-Za-z0-9_\-@.]+$")  

def normalize_email(email):
    if not isinstance(email, str): return None
    email = email.strip().lower()
  
    return email

def validate_and_normalize_users(df_users):
    
    errors = []
    clean_rows = []
    for idx, row in df_users.iterrows():
        uid = str(row.get("ID","")).strip()
        email = row.get("Email","")
        norm_email = normalize_email(email)
        if not uid or not ID_RE.match(uid):
            errors.append(f"Row {idx+1}: invalid ID '{uid}'")
            continue
        if not norm_email or not EMAIL_RE.match(norm_email):
            errors.append(f"Row {idx+1}: invalid email '{email}'")
            continue
        clean_rows.append({"ID":uid, "Name":row.get("Name",""), "Email":norm_email, "Is_Admin":row.get("Is_Admin", False)})
    clean_df = pd.DataFrame(clean_rows)
    return clean_df, errors

def example_report():
    users = get_gs_dataframe(SHEET_NAME, WORKSHEET_USERS)
    att = get_gs_dataframe(SHEET_NAME, WORKSHEET_ATTEND)
    clean_users, errs = validate_and_normalize_users(users)
    if errs:
        print("Validation errors:")
        for e in errs[:10]:
            print(" -", e)
    
    att['Date'] = pd.to_datetime(att['Date'], errors='coerce')
    recent = att[att['Date'] >= (pd.Timestamp.now() - pd.Timedelta(days=30))]
    summary = recent.groupby('ID').size().reset_index(name='punch_count').sort_values('punch_count', ascending=False)
    print(summary.head(20))
    return summary

if __name__ == "__main__":
    example_report()
