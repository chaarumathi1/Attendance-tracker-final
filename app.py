import os
import re
import random
from collections import defaultdict
from datetime import datetime, timedelta, date


from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, jsonify
)
from flask_login import (
    LoginManager, login_user, logout_user,
    login_required, current_user, UserMixin
)
from flask_mail import Mail
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from mailer import send_admin_approval_email, send_otp_email
from auth_utils import (
    authenticate_user, register_user,get_recent_for_user,
    get_calendar_for_user, get_days_map_for_user,
    get_user_dashboard_data, find_user_by_id, hash_password,
    approve_admin_by_email,mark_attendance,
    find_user_by_email, update_user_password,
    get_aggregated_attendance, get_raw_attendance_records
)


import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.FileHandler("app.log"), logging.StreamHandler()]
)

try:
    from sheets import users_ws, attendance_ws
except Exception:
    users_ws = None
    attendance_ws = None





app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = os.environ.get("SECRET_KEY", os.environ.get("FLASK_SECRET", "dev_secret_key"))


login_manager = LoginManager(app)
login_manager.login_view = "login"


mail = Mail(app)
serializer = URLSafeTimedSerializer(app.secret_key)
OWNER_EMAIL = os.environ.get("OWNER_EMAIL")





class SimpleUser(UserMixin):
    def __init__(self, user_dict):
        self.id = user_dict.get("id")
        self.email = user_dict.get("email")
        self.name = user_dict.get("name")
        self.is_admin = bool(user_dict.get("is_admin", False))

    def get_id(self):
        return str(self.id)


@login_manager.user_loader
def load_user(user_id):
    user = find_user_by_id(user_id)
    if not user:
        return None
    user_dict = {
        "id": user.get("ID") or user.get("id"),
        "email": user.get("Email"),
        "name": user.get("Name"),
        "is_admin": str(user.get("Is_Admin", "")).lower() in ("true", "1", "yes")
    }
    return SimpleUser(user_dict)





@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
       
        user_id = (request.form.get("id") or "").strip()
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip()
        password = (request.form.get("password") or "").strip()
        request_admin = bool(request.form.get("request_admin"))

        
        if not user_id or not name or not email or not password:
            flash("All fields are required.", "error")
            return render_template("register.html")

        
        success, msg = register_user(user_id, name, email, password, is_admin=False)

        if success:
            
            if request_admin:
                try:
                    token = serializer.dumps(email, salt="admin-approval-salt")
                    approve_link = url_for("approve_admin", token=token, _external=True)
                    send_admin_approval_email(OWNER_EMAIL, approve_link, email, name)

                    logging.info(f" Admin access requested by {name} ({email}). Approval pending.")
                    flash("Registration submitted. Await admin approval via email.", "info")
                except Exception as e:
                    logging.error(f"Error sending admin approval email to {email}: {e}")
                    flash(f"Error sending approval email: {e}", "error")
            else:
                
                logging.info(f" Registration successful for {name} ({email}).")
                flash("Registration successful! Please log in.", "success")
                return redirect(url_for("login"))
        else:
            logging.warning(f" Registration failed for {email}: {msg}")
            flash(msg, "error")

   
    return render_template("register.html")




def calculate_present_and_absent_for_current_month(user_id):
    today_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    year = today_ist.year
    month = today_ist.month

    # Load present days from sheet
    records = get_days_map_for_user(user_id, year=year, month=month)

    # Present count from sheet
    present_count = len(records)

    # Now calculate working days (till yesterday)
    first_day = date(year, month, 1)
    yesterday = today_ist.date() - timedelta(days=1)

    working_days = 0
    current_date = first_day

    while current_date <= yesterday:
        # Skip Sundays
        if current_date.weekday() != 6:
            working_days += 1
        current_date += timedelta(days=1)

    # Absent = working days - present (excluding today)
    # If the user marked today as Present, add it manually.
    today_str = str(today_ist.day)

    if today_str in records:
        present_count_today = 1
    else:
        present_count_today = 0

    absent_count = working_days - (present_count - present_count_today)

    if absent_count < 0:
        absent_count = 0

    return present_count, absent_count


@app.route("/approve_admin/<token>")
def approve_admin(token):
    
    try:
        email = serializer.loads(token, salt="admin-approval-salt", max_age=86400)  # 24 hours
        ok = approve_admin_by_email(email)
        if ok:
            flash(f"Admin privileges granted for {email}.", "success")
        else:
            flash("Failed to approve admin user.", "error")
    except SignatureExpired:
        flash("Approval link expired (24h limit).", "error")
    except BadSignature:
        flash("Invalid approval link.", "error")
    return redirect(url_for("home"))





@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email_or_id = (request.form.get("user_id") or request.form.get("email") or "").strip()
        password = (request.form.get("password") or "").strip()

        if not email_or_id or not password:
            flash("Please provide both ID/email and password.", "error")
            return redirect(url_for("login"))

        user = authenticate_user(email_or_id, password)
        if not user:
            flash("Invalid credentials.", "error")
            return redirect(url_for("login"))

        
        if user.get("is_admin"):
            otp = str(random.randint(100000, 999999))
            session["pending_admin"] = user
            session["otp_code"] = otp
            session["otp_expiry"] = (datetime.utcnow() + timedelta(minutes=15)).isoformat()
            send_otp_email(user["email"], otp)
            flash("OTP sent to your email. Please verify within 15 minutes.", "info")
            return redirect(url_for("admin_otp"))

       
        user_obj = SimpleUser(user)
        login_user(user_obj)
        session["user"] = user
        flash(f"Welcome, {user.get('name') or user.get('email')}!", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html")





@app.route("/admin_otp")
def admin_otp():
    
    if "pending_admin" not in session:
        flash("Session expired. Please login again.", "error")
        return redirect(url_for("login"))
    user = session["pending_admin"]
    return render_template("admin_otp.html", user_id=user.get("id"))


@app.route("/admin_otp_verify", methods=["POST"])
def admin_otp_verify():
    
    entered_otp = (request.form.get("otp") or "").strip()
    otp = session.get("otp_code")
    expiry_str = session.get("otp_expiry")
    user = session.get("pending_admin")

    if not otp or not expiry_str or not user:
        flash("Session expired. Please login again.", "error")
        return redirect(url_for("login"))

    expiry = datetime.fromisoformat(expiry_str)
    if datetime.utcnow() > expiry:
        flash("OTP expired. Please resend OTP.", "error")
        return redirect(url_for("admin_otp"))

    if entered_otp != otp:
        flash("Invalid OTP.", "error")
        return redirect(url_for("admin_otp"))

    
    user_obj = SimpleUser(user)
    login_user(user_obj)
    session.pop("pending_admin", None)
    session.pop("otp_code", None)
    session.pop("otp_expiry", None)
    flash("OTP verified successfully!", "success")
    return render_template("home.html")


@app.route("/admin_otp_resend", methods=["POST"])
def admin_otp_resend():
    
    user = session.get("pending_admin")
    if not user:
        flash("No pending session. Please login again.", "error")
        return redirect(url_for("login"))

    otp = str(random.randint(100000, 999999))
    session["otp_code"] = otp
    session["otp_expiry"] = (datetime.utcnow() + timedelta(minutes=15)).isoformat()
    send_otp_email(user["email"], otp)
    flash("A new OTP has been sent to your email.", "info")
    return redirect(url_for("admin_otp"))






@app.route("/")
def home():
    return render_template("home.html")


@app.route("/dashboard")
@login_required
def dashboard():
    data = get_user_dashboard_data(current_user.id) or {}
    
    name = data.get("name") or getattr(current_user, "name", "") or getattr(current_user, "email", "")
    user_id_value = data.get("user_id") or getattr(current_user, "id", None)

    
    try:
        present_count, absent_count = calculate_present_and_absent_for_current_month(user_id_value)
    except Exception as e:
        app.logger.exception("Error calculating present/absent: %s", e)
        
        present_count = data.get("monthly_present", 0)
        absent_count = data.get("monthly_absent", 0)

    yearly_present = data.get("yearly_present", 0)
    yearly_absent = data.get("yearly_absent", 0)
    recent = data.get("recent", get_recent_for_user(user_id_value))

   
    now = datetime.utcnow() + timedelta(hours=5, minutes=30)
    cutoff_time = now.replace(hour=18, minute=0, second=0, microsecond=0)
    can_punch = now <= cutoff_time
    is_sunday = now.weekday() == 6  

    return render_template(
        "dashboard.html",
        name=name,
        user_id=user_id_value,
        monthly_present=present_count,
        monthly_absent=absent_count,
        yearly_present=yearly_present,
        yearly_absent=yearly_absent,
        recent=recent,
        can_punch=can_punch,
        is_sunday=is_sunday,
        punch_cutoff="18:00"
    )




@app.route("/logout")
@login_required
def logout():
    logout_user()
    session.clear()
    flash("You’ve been logged out.", "info")
    return redirect(url_for("login"))



@app.route('/punch_attendance', methods=['POST'])
@login_required
def punch_attendance():
    user_id = request.form.get('user_id') or getattr(current_user, 'id', None)
    if not user_id:
        app.logger.error("punch_attendance: missing user_id")
        flash("Error: missing user id", "danger")
        return redirect(url_for('dashboard'))

   
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    app.logger.info(f"Punch attempt: user_id={user_id}, now_ist={now_ist.isoformat()}")

    try:
        
        success, message = mark_attendance(user_id)
        if success:
            flash(message or "Attendance marked successfully!", "success")
        else:
            flash(message or "Attendance was not marked.", "danger")
    except Exception as e:
        app.logger.exception("Failed to mark attendance: %s", e)
        flash("Unexpected error while marking attendance.", "danger")

    return redirect(url_for('dashboard'))


@app.route("/admin")
@login_required
def admin():
    
   
    if not getattr(current_user, "is_admin", False):
        flash("Unauthorized access.", "error")
        return redirect(url_for("dashboard"))

    aggregated = get_aggregated_attendance()  
    raw_records = get_raw_attendance_records()  

    return render_template("admin.html", aggregated=aggregated, raw_records=raw_records)





@app.route('/api/my_attendance', methods=['GET'])
@login_required
def api_my_attendance():
    
    days_map = get_days_map_for_user(current_user.id)   
    recent = get_recent_for_user(current_user.id)     
    return jsonify({"days": days_map, "recent": recent})



@app.route('/api/calendar/<int:year>/<int:month>', methods=['GET'])
@login_required
def api_calendar_month(year, month):
    days_map = get_calendar_for_user(current_user.id, year, month)  

    
    present_days = {
        int(str(k).split('-')[-1]) for k, v in days_map.items() if v
    }

    
    today = date.today()
    total_days = (today - date(year, month, 1)).days + 1
    absent_count = 0

    for i in range(1, total_days + 1):
        d = date(year, month, i)
        if d.weekday() == 6:  
            continue
        if i not in present_days:
            absent_count += 1

    return jsonify({
        "days": days_map,
        "absent_days_count": absent_count
    })

app.config.update(
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,
    SESSION_COOKIE_DOMAIN=None,
)





@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():
    
    errors = {}
    if request.method == "POST":
        email = (request.form.get("email") or "").strip()

        if not email:
            errors["email"] = "Email is required."
            return render_template("forgot_password.html", errors=errors)

       
        user = find_user_by_email(email)
        if not user:
            errors["email"] = "No account found with that email."
            return render_template("forgot_password.html", errors=errors)

        try:
            token = serializer.dumps(email, salt="password-reset-salt")
            reset_link = url_for("reset_password", token=token, _external=True)

            
            send_otp_email(email, f"Click here to reset your password: {reset_link}")
            flash("A password reset link has been sent to your email.", "info")
            return redirect(url_for("login"))
        except Exception as e:
            flash(f"Error sending reset email: {e}", "error")
            return render_template("forgot_password.html", errors=errors)

    return render_template("forgot_password.html", errors=errors)





@app.route("/reset_password/<token>", methods=["GET", "POST"])
def reset_password(token):
    
    try:
        email = serializer.loads(token, salt="password-reset-salt", max_age=3600)
    except SignatureExpired:
        flash("This password reset link has expired.", "error")
        return redirect(url_for("forgot_password"))
    except BadSignature:
        flash("Invalid or tampered reset link.", "error")
        return redirect(url_for("forgot_password"))

    if request.method == "POST":
        pw1 = (request.form.get("password") or "").strip()
        pw2 = (request.form.get("password_confirm") or "").strip()

        if pw1 != pw2:
            flash("Passwords do not match.", "error")
            return render_template("reset_password.html", token=token)

        
        update_user_password(email, pw1)
        flash("Password updated successfully. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("reset_password.html", token=token)
import pandas as pd

def read_attendance_sheet():
    worksheet = attendance_ws
    data = worksheet.get_all_records()
    return pd.DataFrame(data)

import pandas as pd
from datetime import datetime, timedelta, date

# add this import at top of file if not present
from dateutil import parser as dateutil_parser

def safe_parse_date(value):
    """
    Robustly parse many common date representations.
    Returns a datetime.date or None.
    """
    if value is None:
        return None
    s = str(value).strip()
    if s == "" or s.lower() == "nan":
        return None

    # remove leading apostrophe commonly added by Google Sheets
    if s.startswith("'"):
        s = s.lstrip("'").strip()

    # Try iso-like first (fast)
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except Exception:
        pass

    # Try a few common formats quickly
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except Exception:
            continue

    # Fall back to dateutil which is very flexible
    try:
        dt = dateutil_parser.parse(s, dayfirst=False, yearfirst=False)
        return dt.date()
    except Exception:
        return None

@app.route("/admin/user/<int:user_id>")
@login_required
def user_visualization(user_id):

    # Load sheet
    df = read_attendance_sheet()

    # Filter rows for this user
    user_df = df[df["ID"].astype(str) == str(user_id)]

    if user_df.empty:
        return f"No attendance data found for user {user_id}", 404

    # Normalize statuses
    user_df["Status"] = user_df["Status"].astype(str).str.strip().str.lower()

    # ---- NEW CORRECT LOGIC HERE ----
    # Use your properly calculated present + absent
    present_count, absent_count = calculate_present_and_absent_for_current_month(user_id)

    # Prepare line chart
    user_df = user_df.sort_values("Date")
    line_labels = user_df["Date"].astype(str).tolist()
    line_values = user_df["Status"].apply(lambda x: 1 if x == "present" else 0).tolist()

    return render_template(
        "user_visualization.html",
        user_id=user_id,
        total_present=present_count,   # <---- fixed
        absent_days=absent_count,      # <---- fixed
        line_labels=line_labels,
        line_values=line_values
    )




if __name__ == "__main__":
    app.run(debug=True)
