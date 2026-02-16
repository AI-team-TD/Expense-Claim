from typing import Annotated, Dict
from pydantic import Field
import sqlite3
from datetime import datetime, timedelta

# ==================== TOOL 10: Determine Routing Decision ====================
# def determine_routing_decision(
#     fraud_risk_level: Annotated[str, Field(description="Fraud risk level: low, medium, high")],
#     policy_approved: Annotated[bool, Field(description="Whether expense passed policy checks")],
#     policy_reason: Annotated[str, Field(description="Policy check reason/explanation")],
#     amount: Annotated[float, Field(description="Expense amount")],
#     category: Annotated[str, Field(description="Expense category")],
#     is_duplicate: Annotated[bool, Field(description="Whether receipt is duplicate")],
#     date_validation_passed: Annotated[bool, Field(description="Whether date validation passed")] = True,  # ADD THIS
#     approval_level: Annotated[str, Field(description="Required approval level from determine_approval_level")] = None  # ADD THIS
# ) -> dict:
#     """
#     TOOL 10 (UPDATED): Determine routing decision with approval hierarchy integration.
    
#     Now considers:
#     - Fraud risk
#     - Policy compliance  
#     - Date validation
#     - Approval hierarchy based on amount
    
#     Returns: auto_approved, requires_manager_review (with specific approval level), or returned_to_employee
#     """
    
#     # CRITICAL REJECTIONS (immediate return to employee)
    
#     # Reject if duplicate
#     if is_duplicate:
#         return {
#             "routing_decision": "returned_to_employee",
#             "reason": "Duplicate receipt detected. This receipt has already been submitted.",
#             "action": "reject",
#             "requires_manual_review": False,
#             "compliance_issue": True,
#             "compliance_event_type": "duplicate_receipt"
#         }
    
#     # Reject if date validation failed
#     if not date_validation_passed:
#         return {
#             "routing_decision": "returned_to_employee",
#             "reason": "Receipt date is outside acceptable claim period.",
#             "action": "reject",
#             "requires_manual_review": False,
#             "compliance_issue": True,
#             "compliance_event_type": "date_expired"
#         }
    
#     # Reject if policy violations
#     if not policy_approved:
#         return {
#             "routing_decision": "returned_to_employee",
#             "reason": f"Policy violation: {policy_reason}",
#             "action": "return_for_correction",
#             "requires_manual_review": False,
#             "compliance_issue": True,
#             "compliance_event_type": "policy_violation"
#         }
    
#     # HIGH FRAUD RISK → Always escalate to manager/department head/CFO
#     if fraud_risk_level == "high":
#         return {
#             "routing_decision": "requires_manager_review",
#             "reason": "High fraud risk detected. Manual review required.",
#             "action": "review",
#             "requires_manual_review": True,
#             "approval_level_required": approval_level or "manager",
#             "compliance_issue": True,
#             "compliance_event_type": "fraud_detected"
#         }
    
#     # MEDIUM FRAUD RISK + HIGH AMOUNT → Escalate
#     if fraud_risk_level == "medium" and amount > 100:
#         return {
#             "routing_decision": "requires_manager_review",
#             "reason": "Medium fraud risk with high amount. Manager approval required.",
#             "action": "review",
#             "requires_manual_review": True,
#             "approval_level_required": approval_level or "manager",
#             "compliance_issue": True,
#             "compliance_event_type": "unusual_pattern"
#         }
    
#     # APPROVAL HIERARCHY ROUTING (based on amount)
    
#     # Under $500 with low risk → Auto-approve (no approval needed)
#     if amount < 500 and fraud_risk_level == "low":
#         return {
#             "routing_decision": "auto_approved",
#             "reason": "Amount under $500 with low fraud risk. Auto-approved.",
#             "action": "approve",
#             "requires_manual_review": False,
#             "approval_level_required": None,
#             "compliance_issue": False
#         }
    
#     # $500+ → Requires approval based on hierarchy
#     # Use the approval_level passed from determine_approval_level tool
#     if approval_level:
#         approver_role_map = {
#             "manager": "Manager",
#             "department_head": "Department Head",
#             "cfo": "CFO"
#         }
        
#         return {
#             "routing_decision": "requires_manager_review",
#             "reason": f"Amount ${amount:.2f} requires {approver_role_map.get(approval_level, 'Manager')} approval.",
#             "action": "review",
#             "requires_manual_review": True,
#             "approval_level_required": approval_level,
#             "compliance_issue": False
#         }
    
#     # Fallback: any amount over $500 goes to manager
#     return {
#         "routing_decision": "requires_manager_review",
#         "reason": f"Amount ${amount:.2f} requires manager approval.",
#         "action": "review",
#         "requires_manual_review": True,
#         "approval_level_required": "manager",
#         "compliance_issue": False
#     }

def determine_routing_decision(
    fraud_risk_level: Annotated[str, Field(description="low/medium/high")],
    policy_approved: Annotated[bool, Field(description="True if policy check passed")],
    policy_reason: Annotated[str, Field(description="Reason from policy check")],
    amount: Annotated[float, Field(description="Expense amount")],
    category: Annotated[str, Field(description="Expense category")],
    is_duplicate: Annotated[bool, Field(description="True if duplicate receipt detected")],
    date_validation_passed: Annotated[bool, Field(description="True if receipt date is valid")],
    approval_level: Annotated[str, Field(description="Required approval level from determine_approval_level")]
) -> dict:
    """
    ERPNext-Compatible Decision Engine
    Returns one of 4 statuses: approved, rejected, in progress, error
    """
    
    # ─────────────────────────────────────────────────────────────
    # RULE 1: REJECTED - Major Policy Violations
    # ─────────────────────────────────────────────────────────────
    
    # 1a. Fraud Detection
    if fraud_risk_level == "high" or is_duplicate:
        return {
            "decision": "rejected",
            "status": "rejected",
            "reason": "Duplicate receipt detected" if is_duplicate else "High fraud risk - suspicious transaction pattern",
            "requires_review": False
        }
    
    # 1b. Date Validation Failure
    if not date_validation_passed:
        return {
            "decision": "rejected",
            "status": "rejected",
            "reason": "Receipt date expired - claims must be submitted within 90 days",
            "requires_review": False
        }
    
    # 1c. Policy Violation
    if not policy_approved:
        return {
            "decision": "rejected",
            "status": "rejected",
            "reason": policy_reason,
            "requires_review": False
        }
    
    # ─────────────────────────────────────────────────────────────
    # RULE 2: AUTO-APPROVED - Low Risk + Within Threshold
    # ─────────────────────────────────────────────────────────────
    
    AUTO_APPROVAL_THRESHOLD = 500  # $500 auto-approve limit
    
    if amount < AUTO_APPROVAL_THRESHOLD and fraud_risk_level == "low":
        return {
            "decision": "approved",
            "status": "approved",
            "reason": f"Auto-approved: Amount ${amount:.2f} within threshold, low risk, policy compliant",
            "requires_review": False,
            "approval_level": "auto"
        }
    
    # ─────────────────────────────────────────────────────────────
    # RULE 3: IN PROGRESS - Requires Higher Authority Approval
    # ─────────────────────────────────────────────────────────────
    
    # Map approval_level to authority
    authority_map = {
        "manager": "Manager",
        "department_head": "Department Head",
        "cfo": "CFO"
    }
    
    required_authority = authority_map.get(approval_level, "Manager")
    
    return {
        "decision": "in progress",
        "status": "in progress",
        "reason": f"This expense claim exceeds the approval threshold (${AUTO_APPROVAL_THRESHOLD}) and is currently pending approval from {required_authority}.",
        "requires_review": True,
        "approval_level": approval_level,
        "approver_role": required_authority,
        "sla_hours": 24 if approval_level == "manager" else 48
    }

# ==================== TOOL 11: Schedule Payment (For Auto-Approved) ====================
def schedule_payment(
    employee_id: Annotated[int, Field(description="Employee ID")],
    amount: Annotated[float, Field(description="Payment amount")],
    claim_id: Annotated[int, Field(description="Expense claim ID")]
) -> dict:
    """
    TOOL 11: Schedule reimbursement payment for auto-approved claims.
    Returns payment date (next Friday) and reference number.
    """
    try:
        # Calculate next Friday for payment
        today = datetime.now()
        days_until_friday = (4 - today.weekday()) % 7  # Friday is 4
        if days_until_friday == 0:
            days_until_friday = 7  # Next Friday if today is Friday
        
        payment_date = today + timedelta(days=days_until_friday)
        payment_date_str = payment_date.strftime('%Y-%m-%d')
        
        # Generate payment reference
        payment_reference = f"PAY-{claim_id}-{today.strftime('%Y%m%d')}"
        
        # In a real system, you'd integrate with payment system here
        # For now, we just log the scheduled payment
        
        return {
            "success": True,
            "payment_scheduled": True,
            "payment_date": payment_date_str,
            "payment_reference": payment_reference,
            "amount": amount
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# ==================== TOOL 12: Generate Review Summary (For Manager) ====================
def generate_manager_review_summary(
    claim_id: Annotated[int, Field(description="Expense claim ID")],
    employee_id: Annotated[int, Field(description="Employee ID")],
    merchant_name: Annotated[str, Field(description="Merchant name")],
    amount: Annotated[float, Field(description="Expense amount")],
    category: Annotated[str, Field(description="Expense category")],
    fraud_risk_level: Annotated[str, Field(description="Fraud risk level")],
    anomalies: Annotated[str, Field(description="JSON string of detected anomalies")]
) -> dict:
    """
    TOOL 12: Generate a summary document for manager review.
    Returns formatted review summary with all relevant information.
    """
    try:
        import json
        
        # Parse anomalies
        try:
            anomalies_list = json.loads(anomalies) if anomalies else []
        except:
            anomalies_list = []
        
        # Get employee info
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT name, department FROM employees WHERE employee_id = ?
        ''', (employee_id,))
        
        emp_data = cursor.fetchone()
        employee_name = emp_data[0] if emp_data else f"Employee #{employee_id}"
        department = emp_data[1] if emp_data else "Unknown"
        
        # Get employee's claim history (last 30 days)
        thirty_days_ago = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        cursor.execute('''
        SELECT COUNT(*), SUM(total_amount) FROM expense_claims
        WHERE employee_id = ? AND transaction_date >= ?
        ''', (employee_id, thirty_days_ago))
        
        history = cursor.fetchone()
        claim_count = history[0] if history[0] else 0
        total_spent = history[1] if history[1] else 0.0
        
        conn.close()
        
        # Build review summary
        summary = f"""
EXPENSE CLAIM REVIEW REQUIRED
================================

CLAIM INFORMATION:
- Claim ID: #{claim_id}
- Employee: {employee_name} (ID: {employee_id})
- Department: {department}
- Merchant: {merchant_name}
- Amount: ${amount:.2f}
- Category: {category}

FRAUD RISK ASSESSMENT:
- Risk Level: {fraud_risk_level.upper()}
- Anomalies Detected: {len(anomalies_list)}

ANOMALY DETAILS:
"""
        
        if anomalies_list:
            for i, anomaly in enumerate(anomalies_list, 1):
                summary += f"{i}. [{anomaly.get('severity', 'unknown').upper()}] {anomaly.get('message', 'Unknown anomaly')}\n"
        else:
            summary += "No anomalies detected.\n"
        
        summary += f"""
EMPLOYEE HISTORY (Last 30 Days):
- Total Claims: {claim_count}
- Total Amount: ${total_spent:.2f}
- Average per Claim: ${total_spent/claim_count if claim_count > 0 else 0:.2f}

RECOMMENDATION:
{'⚠️ Requires careful review due to detected anomalies' if anomalies_list else '✅ Standard review process'}

ACTION REQUIRED:
Please review and either APPROVE or REJECT this claim within 24 hours.
"""
        
        return {
            "success": True,
            "review_summary": summary,
            "requires_action": True
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }