# full_approval_test_fixed.py

import sqlite3
from datetime import datetime
from approval_hierarchy_tool import determine_approval_level
from approval_tracking_tools import update_approval_status, get_approval_status, get_pending_approvals

# ==================== CONFIG ====================
performed_by = "Automation Test - System"

# Test claims data
test_claims = [
    {"claim_id": 1, "employee_id": 1, "amount": 250, "category": "meal"},         # Manager level
    {"claim_id": 2, "employee_id": 2, "amount": 1500, "category": "travel"},      # Department Head level
    {"claim_id": 3, "employee_id": 3, "amount": 2500, "category": "equipment"}    # CFO level
]

# Approval workflow records to insert (includes employee_id)
workflow_records = [
    (1, 1, 1, 'manager', 'Manager', 'pending', 250),
    (2, 2, 2, 'department_head', 'Department Head', 'pending', 1500),
    (3, 3, 3, 'cfo', 'CFO', 'pending', 2500)
]

# ==================== 0. Setup Workflow Records ====================
conn = sqlite3.connect('expense_tracker.db')
cursor = conn.cursor()

for approval_id, claim_id, employee_id, level, role, status, amount in workflow_records:
    # Check if already exists
    cursor.execute("SELECT approval_id FROM approval_workflow WHERE approval_id = ?", (approval_id,))
    if not cursor.fetchone():
        cursor.execute('''
        INSERT INTO approval_workflow
        (approval_id, claim_id, employee_id, approval_level, approver_role, approval_status, amount, submitted_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (approval_id, claim_id, employee_id, level, role, status, amount, datetime.now()))

conn.commit()
conn.close()
print("✅ Workflow records setup complete.\n")

# ==================== 1. Determine Approval Level ====================
print("=== Step 1: Determine Approval Level ===")
for claim in test_claims:
    approval_info = determine_approval_level(
        amount=claim["amount"],
        employee_id=claim["employee_id"],
        category=claim["category"]
    )
    claim["approval_level"] = approval_info.get("approval_level")
    print(f"Claim Amount: ${claim['amount']} | Approval Level: {claim['approval_level']} | Approver Role: {approval_info.get('approver_role')}")

# ==================== 2. Update Approval Status (Approve, Reject, Escalate) ====================
print("\n=== Step 2: Update Approval Status ===")
actions = ["approved", "rejected", "escalated"]

for claim in test_claims:
    print(f"\n-- Claim ${claim['amount']} --")
    approval_id = claim["claim_id"]  # assuming claim_id = approval_id in test
    for action in actions:
        result = update_approval_status(
            approval_id=approval_id,
            action=action,
            performed_by=performed_by,
            notes=f"Test {action} for amount ${claim['amount']}"
        )
        print(f"Action: {action} | Result: {result['success']} | New Status: {result.get('new_status')}")

# ==================== 3. Get Approval Status and Audit Trail ====================
print("\n=== Step 3: Get Approval Status and Audit Trail ===")
for claim in test_claims:
    status = get_approval_status(claim_id=claim["claim_id"])
    print(f"\nClaim Amount: ${claim['amount']} | Current Status: {status.get('current_status')}")
    print(f"Time in Review (hours): {status.get('time_in_review_hours')} | SLA Breached: {status.get('sla_breached')}")
    print("Approval Timeline:")
    for entry in status.get("timeline", []):
        print(entry)

# ==================== 4. Get Pending Approvals ====================
print("\n=== Step 4: Pending Approvals ===")
pending = get_pending_approvals()
print(f"Total Pending Approvals: {pending['total_pending']}")
for p in pending['approvals']:
    print(f"Claim {p['claim_id']} | Approver Role: {p['approver_role']} | Priority: {p['priority']} | SLA Breached: {p['sla_breached']}")
