#!/usr/bin/env python3
"""
Test script to verify budget deduction flow
Shows where budget deduction should happen
"""
import sys
sys.path.insert(0, '/home/transdata/Documents/ML/expense-system')

from erpnext_tools import deduct_erpnext_budget, get_erpnext_employee_budget
from datetime import datetime

print("=" * 70)
print("BUDGET DEDUCTION TEST")
print("=" * 70)

# Test parameters
employee_id = "HR-EMP-00001"  # Change to real employee ID
category = "meal"
amount = 4513.10

print(f"\n1️⃣  Get current employee budget:")
print(f"   Employee: {employee_id}")
print(f"   Category: {category}")

budget_result = get_erpnext_employee_budget(employee_id)
print(f"\n   Result: {budget_result}")

if budget_result.get("success"):
    budgets = budget_result.get("budgets", [])
    print(f"\n   Current budgets/expenses:")
    for b in budgets:
        print(f"   - {b}")
else:
    print(f"   ⚠️  Error getting budget: {budget_result.get('error')}")

print(f"\n2️⃣  Deduct expense from budget:")
print(f"   Amount to deduct: PKR {amount:,.2f}")

deduct_result = deduct_erpnext_budget(employee_id, category, amount)
print(f"\n   Result: {deduct_result}")

if deduct_result.get("success"):
    print(f"\n   ✅ Budget deducted successfully!")
    print(f"   Remaining: {deduct_result.get('remaining', 'N/A')}")
else:
    print(f"\n   ❌ Failed to deduct budget: {deduct_result.get('error')}")

print(f"\n3️⃣  Get updated employee budget:")
budget_result2 = get_erpnext_employee_budget(employee_id)
print(f"\n   Updated budgets:")
if budget_result2.get("success"):
    budgets = budget_result2.get("budgets", [])
    for b in budgets:
        print(f"   - {b}")
else:
    print(f"   Error: {budget_result2.get('error')}")

print("\n" + "=" * 70)
print("TEST COMPLETE")
print("=" * 70)
