from typing import Annotated
from pydantic import Field
import sqlite3
from datetime import datetime

# ==================== TOOL 19: Update Approval Status ====================
def update_approval_status(
    approval_id: Annotated[int, Field(description="Approval workflow ID from approval_workflow table")],
    action: Annotated[str, Field(description="Action taken: approved, rejected, escalated, reassigned")],
    performed_by: Annotated[str, Field(description="Name or ID of person performing the action (e.g., 'John Doe - Manager', 'system')")],
    notes: Annotated[str, Field(description="Comments or reason for the action")] = None
) -> dict:
    """
    TOOL 19: Update approval status and record action in audit trail.
    
    Based on Microsoft Agent Framework state management patterns:
    - Implements checkpointing for workflow state
    - Records every state transition in approval_history
    - Enables workflow resumption from any point
    - Maintains complete audit trail
    
    Actions:
    - approved: Claim has been approved by required authority
    - rejected: Claim has been rejected with reason
    - escalated: Claim has been escalated to higher authority
    - reassigned: Approval task reassigned to different person
    - pending: Waiting for review (default state)
    - in_review: Currently being reviewed
    
    This tool creates a checkpoint in the approval workflow, allowing the system
    to track exactly where each claim is in the approval process.
    
    Returns updated approval status and creates audit history entry.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Validate approval_id exists
        cursor.execute('''
        SELECT approval_id, claim_id, employee_id, approval_level, approval_status
        FROM approval_workflow
        WHERE approval_id = ?
        ''', (approval_id,))
        
        approval_data = cursor.fetchone()
        
        if not approval_data:
            return {
                "success": False,
                "error": f"Approval workflow ID {approval_id} not found"
            }
        
        current_approval_id, claim_id, employee_id, approval_level, current_status = approval_data
        
        # Update approval workflow status
        cursor.execute('''
        UPDATE approval_workflow
        SET approval_status = ?,
            reviewed_at = ?,
            reviewed_by = ?,
            approval_notes = ?
        WHERE approval_id = ?
        ''', (action, datetime.now(), performed_by, notes, approval_id))
        
        # Record action in approval history (checkpoint)
        cursor.execute('''
        INSERT INTO approval_history
        (approval_id, action, performed_by, performed_at, notes)
        VALUES (?, ?, ?, ?, ?)
        ''', (approval_id, action, performed_by, datetime.now(), notes))
        
        history_id = cursor.lastrowid
        
        # If approved or rejected, update the expense claim status
        if action in ['approved', 'rejected']:
            claim_status = 'approved' if action == 'approved' else 'rejected'
            
            cursor.execute('''
            UPDATE expense_claims
            SET status = ?
            WHERE claim_id = ?
            ''', (claim_status, claim_id))
        
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "approval_id": approval_id,
            "claim_id": claim_id,
            "previous_status": current_status,
            "new_status": action,
            "performed_by": performed_by,
            "history_id": history_id,
            "checkpoint_created": True,
            "message": f"Approval {action} by {performed_by}. Audit trail updated."
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# ==================== TOOL 20: Get Approval Status ====================
def get_approval_status(
    claim_id: Annotated[int, Field(description="Expense claim ID to check approval status")]
) -> dict:
    """
    TOOL 20: Retrieve current approval status and complete history for a claim.
    
    Based on Microsoft Agent Framework thread management patterns:
    - Retrieves current workflow state (checkpoint)
    - Returns complete approval timeline
    - Shows who performed each action and when
    
    Returns approval workflow details and full audit history.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Get current approval workflow state
        cursor.execute('''
        SELECT approval_id, employee_id, approval_level, approver_role, 
               approval_status, amount, category, approval_priority, 
               sla_hours, submitted_at, reviewed_at, reviewed_by, approval_notes
        FROM approval_workflow
        WHERE claim_id = ?
        ORDER BY submitted_at DESC
        LIMIT 1
        ''', (claim_id,))
        
        approval_data = cursor.fetchone()
        
        if not approval_data:
            return {
                "success": False,
                "message": "No approval workflow found for this claim"
            }
        
        # Parse approval data
        (approval_id, employee_id, approval_level, approver_role, 
         approval_status, amount, category, approval_priority, 
         sla_hours, submitted_at, reviewed_at, reviewed_by, approval_notes) = approval_data
        
        # Get complete approval history (all checkpoints)
        cursor.execute('''
        SELECT history_id, action, performed_by, performed_at, notes
        FROM approval_history
        WHERE approval_id = ?
        ORDER BY performed_at ASC
        ''', (approval_id,))
        
        history_entries = cursor.fetchall()
        
        # Format history timeline
        timeline = []
        for entry in history_entries:
            timeline.append({
                "history_id": entry[0],
                "action": entry[1],
                "performed_by": entry[2],
                "performed_at": entry[3],
                "notes": entry[4]
            })
        
        # Calculate time in review
        submitted_dt = datetime.fromisoformat(submitted_at) if submitted_at else None
        reviewed_dt = datetime.fromisoformat(reviewed_at) if reviewed_at else None
        
        if submitted_dt:
            if reviewed_dt:
                time_in_review_hours = (reviewed_dt - submitted_dt).total_seconds() / 3600
            else:
                time_in_review_hours = (datetime.now() - submitted_dt).total_seconds() / 3600
        else:
            time_in_review_hours = 0
        
        # Check SLA compliance
        sla_breached = time_in_review_hours > sla_hours if sla_hours else False
        
        conn.close()
        
        return {
            "success": True,
            "approval_id": approval_id,
            "claim_id": claim_id,
            "employee_id": employee_id,
            "current_status": approval_status,
            "approval_level": approval_level,
            "approver_role": approver_role,
            "amount": amount,
            "category": category,
            "priority": approval_priority,
            "sla_hours": sla_hours,
            "time_in_review_hours": round(time_in_review_hours, 2),
            "sla_breached": sla_breached,
            "submitted_at": submitted_at,
            "reviewed_at": reviewed_at,
            "reviewed_by": reviewed_by,
            "approval_notes": approval_notes,
            "timeline": timeline,
            "total_actions": len(timeline)
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# ==================== TOOL 21: Get Pending Approvals ====================
def get_pending_approvals(
    approver_role: Annotated[str, Field(description="Role of approver: manager, department_head, or cfo")] = None,
    priority: Annotated[str, Field(description="Filter by priority: normal, high, urgent")] = None
) -> dict:
    """
    TOOL 21: Retrieve all pending approvals, optionally filtered by role and priority.
    
    This enables managers/department heads/CFOs to see their approval queue.
    Shows claims waiting for their review, sorted by priority and SLA.
    
    Returns list of pending approvals with relevant details.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Build query with filters
        query = '''
        SELECT 
            aw.approval_id,
            aw.claim_id,
            aw.employee_id,
            e.name as employee_name,
            e.department,
            aw.approval_level,
            aw.approver_role,
            aw.amount,
            aw.category,
            aw.approval_priority,
            aw.sla_hours,
            aw.submitted_at,
            ec.merchant_name,
            ec.fraud_risk_level
        FROM approval_workflow aw
        LEFT JOIN employees e ON aw.employee_id = e.employee_id
        LEFT JOIN expense_claims ec ON aw.claim_id = ec.claim_id
        WHERE aw.approval_status = 'pending'
        '''
        
        params = []
        
        if approver_role:
            query += ' AND aw.approval_level = ?'
            params.append(approver_role)
        
        if priority:
            query += ' AND aw.approval_priority = ?'
            params.append(priority)
        
        query += ' ORDER BY aw.approval_priority DESC, aw.submitted_at ASC'
        
        cursor.execute(query, params)
        results = cursor.fetchall()
        
        # Format results
        pending_approvals = []
        for row in results:
            submitted_dt = datetime.fromisoformat(row[11]) if row[11] else None
            time_waiting_hours = (datetime.now() - submitted_dt).total_seconds() / 3600 if submitted_dt else 0
            sla_breached = time_waiting_hours > row[10] if row[10] else False
            
            pending_approvals.append({
                "approval_id": row[0],
                "claim_id": row[1],
                "employee_id": row[2],
                "employee_name": row[3],
                "department": row[4],
                "approval_level": row[5],
                "approver_role": row[6],
                "amount": row[7],
                "category": row[8],
                "priority": row[9],
                "sla_hours": row[10],
                "time_waiting_hours": round(time_waiting_hours, 2),
                "sla_breached": sla_breached,
                "submitted_at": row[11],
                "merchant_name": row[12],
                "fraud_risk_level": row[13]
            })
        
        conn.close()
        
        # Group by priority
        urgent = [a for a in pending_approvals if a['priority'] == 'urgent']
        high = [a for a in pending_approvals if a['priority'] == 'high']
        normal = [a for a in pending_approvals if a['priority'] == 'normal']
        
        return {
            "success": True,
            "total_pending": len(pending_approvals),
            "urgent_count": len(urgent),
            "high_count": len(high),
            "normal_count": len(normal),
            "sla_breached_count": sum(1 for a in pending_approvals if a['sla_breached']),
            "approvals": pending_approvals,
            "filtered_by_role": approver_role,
            "filtered_by_priority": priority
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }