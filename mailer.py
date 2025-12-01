import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()

EMAIL_ADDRESS = os.getenv("SMTP_USER") or os.getenv("EMAIL_ADDRESS")
EMAIL_PASSWORD = os.getenv("SMTP_PASS") or os.getenv("EMAIL_PASSWORD")


def send_email_simple(to, subject, message):
    
    try:
        msg = MIMEMultipart()
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = to
        msg["Subject"] = subject
        msg.attach(MIMEText(message, "plain"))

        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            server.send_message(msg)

        print(f"Email sent to {to}")
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        return False



def send_admin_approval_email(approve_link, new_user_email, new_user_name):
    
    subject = "Admin Approval Request – Attendance Tracker"
    body = (
        f"Hello,\n\n"
        f"{new_user_name} ({new_user_email}) has requested admin access.\n"
        f"Please click the link below to approve them:\n\n"
        f"{approve_link}\n\n"
        f"This link will expire in 24 hours.\n\n"
        f"Thank you!"
    )

    # Send to OWNER_EMAIL from .env
    from os import getenv
    owner_email = getenv("OWNER_EMAIL")

    return send_email_simple(owner_email, subject, body)





def send_otp_email(to, otp):
    
    subject = "Your OTP Code – Attendance Tracker"
    body = (
        f"Hello,\n\n"
        f"Your One-Time Password (OTP) is: {otp}\n\n"
        f"This code will expire in 15 minutes.\n"
        f"If you did not request this, please ignore this email."
    )
    return send_email_simple(to, subject, body)
