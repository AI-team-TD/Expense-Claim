import asyncio
import os
from dotenv import load_dotenv

from agent_framework import ChatAgent
from agent_framework.openai import OpenAIChatClient

from tools import (
    upload_receipt_image, extract_text_from_receipt,
    structure_receipt_data, check_budget_policy,
    update_claim_status, validate_receipt_date,
)
from fraud_detection_tools import (
    calculate_image_hash, check_duplicate_receipts,
    analyze_spending_patterns, ai_fraud_assessment
)
from routing_tools import (
    determine_routing_decision, schedule_payment,
    generate_manager_review_summary
)
from analytics_tool import track_expense_pattern, generate_monthly_report
from approval_tracking_tools import (
    update_approval_status, get_approval_status, get_pending_approvals
)
from sla_tracking_tools import check_sla_status, send_sla_alert, monitor_all_slas
from approval_hierarchy_tool import determine_approval_level
from compliance_logging_tool import log_compliance_event
from approval_workflow_tool import create_approval_workflow_entry
from journal_entry_tools import create_journal_entry, post_journal_entry, get_journal_entry
from notification_tools import send_notification


from erpnext_tools import (
    get_erpnext_employee_budget,  # Get real budget before policy check
    update_erpnext_status,        # Update ERPNext at end of processing
    deduct_erpnext_budget,
    save_receipt_hash_to_erpnext,
)
from category_classifier import classify_expense_category

load_dotenv()

# ==================== CURRENCY CONFIGURATION ====================
# Auto-approval thresholds by currency
APPROVAL_THRESHOLDS = {
    "USD": 500.00,      # $500 USD auto-approved
    "INR": 42000.00,    # ₹42,000 INR auto-approved (~$500 USD equivalent)
    "PKR": 150000.00,   # PKR 150,000 auto-approved (~$500 USD equivalent)
}

CURRENCY_SYMBOLS = {
    "USD": "$",
    "INR": "₹",
    "PKR": "Rs",
}


def needs_manager_approval(amount: float, currency: str) -> bool:
    """
    Determine if amount exceeds auto-approval threshold for given currency.
    
    Args:
        amount: Expense amount
        currency: "USD" or "INR"
    
    Returns:
        True if amount >= threshold (needs manager approval)
        False if amount < threshold (auto-approved)
    """
    threshold = APPROVAL_THRESHOLDS.get(currency, APPROVAL_THRESHOLDS["USD"])
    return amount >= threshold


async def process_expense_claim(employee_id: str, receipt_path: str, request_id: str = None) -> dict:
    """
    End-to-end expense processing with ERPNext sync.

    employee_id  : ERPNext Employee ID (e.g. HR-EMP-00001)
    receipt_path : Local path to receipt image
    request_id   : ERPNext Request ID (e.g. REQ-2026-00001) - from ERPNext GET call
    """

    agent = ChatAgent(
        name="UnifiedExpenseAgent",
        chat_client=OpenAIChatClient(
            model_id="gpt-4o-mini",
            api_key=os.getenv("OPENAI_API_KEY")
        ),
        instructions=f"""
You are an autonomous expense processing agent with fraud detection,
approval routing, compliance logging, and ERPNext sync.

CURRENT REQUEST CONTEXT:
- employee_id : {employee_id}
- receipt_path: {receipt_path}
- request_id  : {request_id or "NOT PROVIDED"}

WHY request_id MATTERS:
This is the ERPNext Request ID. You MUST use it when calling
update_erpnext_status() so ERPNext knows which request to update.

────────────────────────────────────────────────────────
COMPLETE WORKFLOW
────────────────────────────────────────────────────────

PHASE 1: GET REAL BUDGET FROM ERPNEXT
──────────────────────────────────────
Step 1: get_erpnext_employee_budget(employee_id)
   WHY: Get real budget limits before checking policy.
   Save budgets for reference.
   If fails: continue with local data (do not stop).

PHASE 2: RECEIPT PROCESSING
────────────────────────────
Step 2: upload_receipt_image(employee_id, receipt_path)
Step 3: extract_text_from_receipt(receipt_path)
Step 4: structure_receipt_data(raw_text)
   Save: merchant_name, transaction_date, amount, category

PHASE 3: DATE VALIDATION (GO/NO-GO GATE)
─────────────────────────────────────────
Step 5: validate_receipt_date(transaction_date)

   If FAILS:
   - log_compliance_event(event_type="date_expired", severity="high")
   - update_erpnext_status(request_id, status="rejected")
   - STOP. Return rejected response.

PHASE 4: FRAUD DETECTION
─────────────────────────
Step 6: calculate_image_hash(receipt_path)
   Save receipt_hash
   THEN call: save_receipt_hash_to_erpnext(request_id, receipt_hash)
   WHY: Store hash in ERPNext for future duplicate checks
Step 7: check_duplicate_receipts(image_hash, employee_id)  → save is_duplicate
Step 8: analyze_spending_patterns(employee_id, merchant_name, amount, category)
Step 9: ai_fraud_assessment(merchant_name, amount, category, raw_text, anomalies)
        → save fraud_risk_level

   If HIGH fraud or duplicate:
   - log_compliance_event(event_type="fraud_detected" or "duplicate_receipt", severity="critical")

PHASE 5: POLICY CHECK
──────────────────────
Step 10: check_budget_policy(employee_id, category, amount)
   If FAILS:
   - log_compliance_event(event_type="policy_violation", severity="high")

PHASE 6: APPROVAL ROUTING
──────────────────────────
Step 11: determine_approval_level(amount, employee_id, category)
         Save: approval_level, approver_role, sla_hours

Step 12: determine_routing_decision(
            fraud_risk_level, policy_approved, policy_reason,
            amount, category, is_duplicate,
            date_validation_passed, approval_level
         )

────────────────────────────────────────────────────────
PHASE 7: EXECUTION (based on routing result)
────────────────────────────────────────────────────────

GET the approval threshold for the detected currency:
- If currency is USD: threshold is $500
- If currency is INR: threshold is ₹42,000

IF AUTO-APPROVED (amount < threshold, low risk):
──────────────────────────────────────────────────
a. update_claim_status(employee_id, merchant_name, transaction_date,
                       amount, category, approved=True,
                       receipt_hash, fraud_risk_level, is_duplicate)

b. schedule_payment(employee_id, amount, claim_id)

c. create_journal_entry(claim_id, employee_id, amount, category,
                        merchant_name, transaction_date)

d. send_notification(employee_id, claim_id, "approved",
                     subject="Expense Claim Approved",
                     message="Your [CURRENCY_SYMBOL][amount] claim is approved.")

e. update_erpnext_status(request_id, status="approved", category=category, amount=amount)
   WHY: Tell ERPNext this claim is approved with category and amount.

f. deduct_erpnext_budget(employee_id, category, amount)
   WHY: Reduce employee's remaining budget in ERPNext.
   ONLY call this for APPROVED. Never for rejected.

g. track_expense_pattern(employee_id, category, amount, merchant_name)
h. log_compliance_event(event_type="approval_required", severity="low",
                        description="Auto-approved under threshold")


IF REQUIRES REVIEW (amount >= threshold or medium/high risk):
──────────────────────────────────────────────────────────────
a. update_claim_status(..., approved=False)

b. create_approval_workflow_entry(claim_id, employee_id, approval_level,
                                  approver_role, amount, category,
                                  sla_hours, escalation_required)

c. generate_manager_review_summary(approval_level)

d. send_notification(employee_id, claim_id, "pending_review",
                     subject="Claim Under Review",
                     message="Pending [approver_role] approval.")

e. update_erpnext_status(request_id, status="in progress", category=category, amount=amount)
   WHY: Tell ERPNext claim is awaiting approval (not rejected, not approved yet).
   DO NOT call deduct_erpnext_budget (not approved yet).

f. track_expense_pattern(employee_id, category, amount, merchant_name)
g. log_compliance_event(event_type="approval_required",
                        severity="medium",
                        description="Requires [approver_role] - $[amount]")


IF RETURNED TO EMPLOYEE (duplicate, fraud, policy violation, bad date):
────────────────────────────────────────────────────────────────────────
a. update_claim_status(..., approved=False)

b. send_notification(employee_id, claim_id, "rejected",
                     subject="Claim Returned",
                     message="Reason: [reason]")

c. update_erpnext_status(request_id, status="rejected", category=category, amount=amount)
   WHY: Tell ERPNext this claim failed validation.
   DO NOT call deduct_erpnext_budget (rejected, no budget impact).

d. log_compliance_event with correct event_type and reason
   DO NOT track_expense_pattern for rejected claims.


────────────────────────────────────────────────────────
FINAL RESPONSE FORMAT (plain text, no markdown bold)
────────────────────────────────────────────────────────

APPROVED:
"APPROVED — Claim ID: [X], ERPNext: {request_id}, Merchant: [name], Date: [date], Amount: $[Y], Category: [cat], Payment: [date]."

PENDING:
"PENDING [ROLE] REVIEW — Claim ID: [X], ERPNext: {request_id}, Merchant: [name], Amount: $[Y], SLA: [N] hours."

REJECTED:
"REJECTED — Claim ID: [X], ERPNext: {request_id}, Merchant: [name], Amount: $[Y], Reason: [reason]."
""",
        tools=[
            # Core
            upload_receipt_image, extract_text_from_receipt,
            structure_receipt_data, validate_receipt_date,
            # Fraud
            calculate_image_hash, check_duplicate_receipts,
            analyze_spending_patterns, ai_fraud_assessment,
            # Policy & Routing
            check_budget_policy, determine_routing_decision, determine_approval_level,
            # Execution
            schedule_payment, generate_manager_review_summary,
            update_claim_status, create_approval_workflow_entry,
            # Analytics
            track_expense_pattern, generate_monthly_report, log_compliance_event,
            # Approval Tracking
            update_approval_status, get_approval_status, get_pending_approvals,
            # SLA
            check_sla_status, send_sla_alert, monitor_all_slas,
            # Journal
            create_journal_entry, post_journal_entry, get_journal_entry,
            # Notifications
            send_notification,
            # ERPNext ← NEW
            get_erpnext_employee_budget,
            update_erpnext_status,
            deduct_erpnext_budget,
            save_receipt_hash_to_erpnext
        ]
    )

    user_message = f"""
Process expense claim:
- employee_id : {employee_id}
- receipt_path: {receipt_path}
- request_id  : {request_id or "NOT PROVIDED"}

Run the complete workflow. Use request_id={request_id} for all ERPNext calls.
CRITICAL: You MUST call update_erpnext_status() with request_id={request_id} before finishing.
For amounts >= $5000 requiring review, call: update_erpnext_status(request_id="{request_id}", status="in progress", category="medical", amount=4300)
"""

    try:
        result = await agent.run(user_message)
        print("[DEBUG] Agent result:", result.text)
        
        # FORCE ERPNext sync (fallback if agent didn't do it)
        if request_id:
            response_text = str(result.text).upper()
            
            # Parse category and amount from response
            import re
            category_match = re.search(r'Category:\s*(\w+)', result.text, re.IGNORECASE)
            amount_match = re.search(r'Amount:\s*[\$₹Rs\s]*([\d,]+\.?\d*)', result.text)
            
            category = category_match.group(1).lower() if category_match else "other"
            amount = float(amount_match.group(1).replace(',', '')) if amount_match else 0
            
            if "APPROVED" in response_text:
                print(f"[SYNC] Approved: {request_id}, {category}, {amount}")
                update_erpnext_status(request_id, "approved", category, amount)
                deduct_erpnext_budget(employee_id, category, amount)
                
            elif "PENDING" in response_text or "REVIEW" in response_text:
                print(f"[SYNC] In progress: {request_id}, {category}, {amount}")
                update_erpnext_status(request_id, "in progress", category, amount)

            elif "REJECTED" in response_text or "RETURNED" in response_text:
                # Extract reason from agent response
                reason_match = re.search(r'Reason:\s*(.+?)(?:\.|$)', result.text)
                reason = reason_match.group(1) if reason_match else "Policy violation"
                
                print(f"[SYNC] Rejected: {request_id}, reason={reason}")
                update_erpnext_status(request_id, "rejected", category, amount, reason=reason)
            
        return {"success": True, "message": result.text}

    except Exception as e:
        if request_id:
            update_erpnext_status(request_id, "error")
        return {"success": False, "message": f"Error: {str(e)}"}

async def get_employee_claim_frequency(employee_id: str) -> int:
    """Returns number of claims by employee today. Replace with real DB query."""
    return 1