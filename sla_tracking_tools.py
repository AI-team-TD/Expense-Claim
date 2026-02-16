from typing import Annotated
from pydantic import Field
import sqlite3
from datetime import datetime, timedelta

# ==================== TOOL 22: Check SLA Status ====================
def check_sla_status(
    approval_id: Annotated[int, Field(description="Approval workflow ID to check")]
) -> dict:
    """
    TOOL 22: Check if approval is within SLA or breached.
    Returns SLA status and time remaining/overdue.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT approval_id, claim_id, sla_hours, submitted_at, approval_status
        FROM approval_workflow
        WHERE approval_id = ?
        ''', (approval_id,))
        
        data = cursor.fetchone()
        conn.close()
        
        if not data:
            return {"success": False, "error": "Approval not found"}
        
        approval_id, claim_id, sla_hours, submitted_at, status = data
        
        if status in ['approved', 'rejected']:
            return {
                "success": True,
                "sla_status": "completed",
                "is_breached": False,
                "approval_status": status
            }
        
        submitted_dt = datetime.fromisoformat(submitted_at)
        now = datetime.now()
        elapsed_hours = (now - submitted_dt).total_seconds() / 3600
        deadline = submitted_dt + timedelta(hours=sla_hours)
        hours_remaining = (deadline - now).total_seconds() / 3600
        
        is_breached = elapsed_hours > sla_hours
        
        return {
            "success": True,
            "approval_id": approval_id,
            "claim_id": claim_id,
            "sla_status": "breached" if is_breached else "within_sla",
            "is_breached": is_breached,
            "sla_hours": sla_hours,
            "elapsed_hours": round(elapsed_hours, 2),
            "hours_remaining": round(hours_remaining, 2),
            "deadline": deadline.isoformat(),
            "submitted_at": submitted_at
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}


# ==================== TOOL 23: Send SLA Alert ====================
def send_sla_alert(
    approval_id: Annotated[int, Field(description="Approval workflow ID")],
    alert_type: Annotated[str, Field(description="Alert type: warning, breach, escalation")],
    recipient: Annotated[str, Field(description="Who to notify (manager, department_head, cfo)")]
) -> dict:
    """
    TOOL 23: Send SLA alert notification.
    In production: sends email/Slack message.
    For now: logs to compliance system.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT claim_id, employee_id, amount, approval_level, sla_hours, submitted_at
        FROM approval_workflow
        WHERE approval_id = ?
        ''', (approval_id,))
        
        data = cursor.fetchone()
        
        if not data:
            return {"success": False, "error": "Approval not found"}
        
        claim_id, employee_id, amount, approval_level, sla_hours, submitted_at = data
        
        # Log notification in compliance system
        message = f"SLA {alert_type} for claim #{claim_id} requiring {approval_level} approval"
        
        cursor.execute('''
        INSERT INTO compliance_logs
        (event_type, severity, claim_id, employee_id, description, logged_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ''', ('sla_alert', 'high', claim_id, employee_id, message, datetime.now()))
        
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "alert_sent": True,
            "alert_type": alert_type,
            "recipient": recipient,
            "claim_id": claim_id,
            "message": f"SLA alert sent to {recipient}"
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}


# ==================== TOOL 24: Monitor All SLAs ====================
def monitor_all_slas() -> dict:
    """
    TOOL 24: Check all pending approvals for SLA status.
    Returns list of breached and at-risk approvals.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT approval_id, claim_id, sla_hours, submitted_at, approval_level
        FROM approval_workflow
        WHERE approval_status = 'pending'
        ''')
        
        results = cursor.fetchall()
        conn.close()
        
        breached = []
        at_risk = []
        within_sla = []
        
        for row in results:
            approval_id, claim_id, sla_hours, submitted_at, approval_level = row
            
            submitted_dt = datetime.fromisoformat(submitted_at)
            elapsed_hours = (datetime.now() - submitted_dt).total_seconds() / 3600
            remaining_hours = sla_hours - elapsed_hours
            
            item = {
                "approval_id": approval_id,
                "claim_id": claim_id,
                "approval_level": approval_level,
                "elapsed_hours": round(elapsed_hours, 2),
                "remaining_hours": round(remaining_hours, 2)
            }
            
            if elapsed_hours > sla_hours:
                breached.append(item)
            elif remaining_hours < 6:  # At risk: less than 6 hours remaining
                at_risk.append(item)
            else:
                within_sla.append(item)
        
        return {
            "success": True,
            "total_pending": len(results),
            "breached_count": len(breached),
            "at_risk_count": len(at_risk),
            "within_sla_count": len(within_sla),
            "breached": breached,
            "at_risk": at_risk
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}