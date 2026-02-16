from typing import Annotated
from pydantic import Field
import sqlite3
from datetime import datetime
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os

# ==================== TOOL 28: Send Notification (WITH REAL EMAIL) ====================
def send_notification(
    employee_id: Annotated[int, Field(description="Employee ID to notify")],
    claim_id: Annotated[int, Field(description="Expense claim ID")],
    notification_type: Annotated[str, Field(description="Type: approved, pending_review, rejected, payment_scheduled")],
    subject: Annotated[str, Field(description="Notification subject")],
    message: Annotated[str, Field(description="Notification message body")]
) -> dict:
    """
    TOOL 28: Send notification to employee about claim status.
    
    Based on Microsoft Agent Framework proactive messaging pattern.
    Sends actual emails if SMTP configured, otherwise logs only.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Create notifications table if not exists
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            claim_id INTEGER,
            notification_type TEXT NOT NULL,
            channel TEXT DEFAULT 'email',
            subject TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            sent_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (employee_id) REFERENCES employees(employee_id),
            FOREIGN KEY (claim_id) REFERENCES expense_claims(claim_id)
        )
        ''')
        
        # Get employee info
        cursor.execute('SELECT name, email FROM employees WHERE employee_id = ?', (employee_id,))
        emp_data = cursor.fetchone()
        
        if not emp_data:
            return {"success": False, "error": "Employee not found"}
        
        employee_name = emp_data[0]
        employee_email = emp_data[1] if len(emp_data) > 1 else None
        
        # Insert notification record
        cursor.execute('''
        INSERT INTO notifications
        (employee_id, claim_id, notification_type, channel, subject, message)
        VALUES (?, ?, ?, ?, ?, ?)
        ''', (employee_id, claim_id, notification_type, 'email', subject, message))
        
        notification_id = cursor.lastrowid
        
        # Try to send actual email if SMTP configured
        email_sent = False
        if employee_email and os.getenv('SMTP_SERVER'):
            try:
                email_sent = send_email_smtp(employee_email, subject, message)
            except Exception as e:
                print(f"[EMAIL ERROR] {str(e)}")
                email_sent = False
        
        # Update status
        status = 'sent' if email_sent else 'logged'
        cursor.execute('''
        UPDATE notifications
        SET status = ?, sent_at = ?
        WHERE notification_id = ?
        ''', (status, datetime.now(), notification_id))
        
        # Console log
        print(f"[NOTIFICATION] To: {employee_name} ({employee_email or 'no email'})")
        print(f"[NOTIFICATION] Subject: {subject}")
        print(f"[NOTIFICATION] Status: {status}")
        
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "notification_sent": email_sent,
            "notification_id": notification_id,
            "employee_id": employee_id,
            "employee_name": employee_name,
            "notification_type": notification_type,
            "channel": "email",
            "status": status,
            "message": f"Notification {'sent' if email_sent else 'logged'} for {employee_name}"
        }
        
    except Exception as e:
        return {
            "success": False,
            "notification_sent": False,
            "error": str(e)
        }


def send_email_smtp(to_email: str, subject: str, message: str) -> bool:
    """
    Send actual email via SMTP.
    
    Requires environment variables:
    - SMTP_SERVER (e.g., smtp.gmail.com)
    - SMTP_PORT (e.g., 587)
    - SMTP_USERNAME
    - SMTP_PASSWORD
    """
    try:
        smtp_server = os.getenv('SMTP_SERVER')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_username = os.getenv('SMTP_USERNAME')
        smtp_password = os.getenv('SMTP_PASSWORD')
        from_email = smtp_username
        
        # Create message
        msg = MIMEMultipart()
        msg['From'] = from_email
        msg['To'] = to_email
        msg['Subject'] = subject
        
        msg.attach(MIMEText(message, 'plain'))
        
        # Send email
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()
        server.login(smtp_username, smtp_password)
        server.send_message(msg)
        server.quit()
        
        return True
        
    except Exception as e:
        print(f"[SMTP ERROR] {str(e)}")
        return False