from typing import Annotated
from pydantic import Field
import sqlite3
from datetime import datetime

# ==================== TOOL 18: Create Approval Workflow Entry ====================
def create_approval_workflow_entry(
    claim_id: Annotated[int, Field(description="Expense claim ID")],
    employee_id: Annotated[int, Field(description="Employee ID")],
    approval_level: Annotated[str, Field(description="Approval level: manager, department_head, or cfo")],
    approver_role: Annotated[str, Field(description="Role of the approver")],
    approver_department: Annotated[str, Field(description="Department of the approver")],
    amount: Annotated[float, Field(description="Claim amount")],
    category: Annotated[str, Field(description="Expense category")],
    approval_priority: Annotated[str, Field(description="Priority: normal, high, urgent")],
    sla_hours: Annotated[int, Field(description="SLA in hours for approval")],
    escalation_required: Annotated[bool, Field(description="Whether escalation is needed")]
) -> dict:
    """
    TOOL 18: Create an approval workflow entry in the database.
    
    This tool logs the approval request and tracks its status through the workflow.
    Used when claims require manager, department head, or CFO approval.
    
    Returns the approval workflow ID for tracking.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Insert approval workflow entry
        cursor.execute('''
        INSERT INTO approval_workflow
        (claim_id, employee_id, approval_level, approver_role, approver_department,
         approval_status, amount, category, approval_priority, sla_hours, 
         escalation_required, submitted_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (claim_id, employee_id, approval_level, approver_role, approver_department,
              'pending', amount, category, approval_priority, sla_hours,
              escalation_required, datetime.now()))
        
        approval_id = cursor.lastrowid
        
        # Log initial action in approval history
        cursor.execute('''
        INSERT INTO approval_history
        (approval_id, action, performed_by, notes)
        VALUES (?, ?, ?, ?)
        ''', (approval_id, 'submitted', 'system', 
              f'Claim submitted for {approval_level} approval'))
        
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "approval_id": approval_id,
            "approval_level": approval_level,
            "approver_role": approver_role,
            "approval_status": "pending",
            "sla_hours": sla_hours,
            "message": f"Approval workflow created. Requires {approver_role} approval."
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }