from typing import Annotated
from pydantic import Field
import sqlite3

# ==================== TOOL 16: Determine Approval Level ====================
def determine_approval_level(
    amount: Annotated[float, Field(description="Expense claim amount")],
    employee_id: Annotated[int, Field(description="Employee ID")],
    category: Annotated[str, Field(description="Expense category")]
) -> dict:
    """
    TOOL 16: Determine which approval level is required based on amount thresholds.
    
    Based on Microsoft Agent Framework conditional routing patterns:
    - Uses amount-based routing logic
    - Returns appropriate approver role and department
    - Provides clear escalation path
    
    Approval Hierarchy:
    - Under $500: Manager approval
    - $500 - $2000: Department Head approval
    - Over $2000: CFO approval
    
    Returns approval level, approver role, and escalation details.
    """
    try:
        # Get employee department for routing
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT name, department FROM employees WHERE employee_id = ?
        ''', (employee_id,))
        
        emp_data = cursor.fetchone()
        conn.close()
        
        if not emp_data:
            return {
                "success": False,
                "error": f"Employee {employee_id} not found"
            }
        
        employee_name = emp_data[0]
        department = emp_data[1]
        
        # Determine approval level based on amount
        if amount < 500:
            approval_level = "manager"
            approver_role = "Manager"
            approver_department = department
            escalation_required = False
            approval_priority = "normal"
            sla_hours = 24
            
        elif 500 <= amount < 2000:
            approval_level = "department_head"
            approver_role = "Department Head"
            approver_department = department
            escalation_required = True
            approval_priority = "high"
            sla_hours = 48
            
        else:  # amount >= 2000
            approval_level = "cfo"
            approver_role = "CFO"
            approver_department = "Finance"
            escalation_required = True
            approval_priority = "urgent"
            sla_hours = 72
        
        return {
            "success": True,
            "approval_level": approval_level,
            "approver_role": approver_role,
            "approver_department": approver_department,
            "employee_name": employee_name,
            "employee_department": department,
            "amount": amount,
            "category": category,
            "escalation_required": escalation_required,
            "approval_priority": approval_priority,
            "sla_hours": sla_hours,
            "routing_reason": f"Amount ${amount:.2f} requires {approver_role} approval"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# ==================== TOOL 16B: Get Approval Routing Details ====================
def get_approval_routing_details(
    approval_level: Annotated[str, Field(description="Approval level: manager, department_head, or cfo")],
    employee_id: Annotated[int, Field(description="Employee ID")]
) -> dict:
    """
    TOOL 16B (Optional): Get detailed routing information for approval workflow.
    
    This tool provides additional details like:
    - Approver contact information
    - Alternative approvers
    - Escalation path if primary approver is unavailable
    
    Can be extended to integrate with HR systems or directory services.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Get employee info
        cursor.execute('''
        SELECT name, department FROM employees WHERE employee_id = ?
        ''', (employee_id,))
        
        emp_data = cursor.fetchone()
        if not emp_data:
            return {"success": False, "error": "Employee not found"}
        
        employee_name, department = emp_data
        
        # Define approval routing (in real system, this would query HR database)
        approval_routing = {
            "manager": {
                "primary_approver": f"{department} Manager",
                "backup_approver": f"{department} Senior Manager",
                "notification_email": f"{department.lower()}.manager@company.com",
                "escalation_path": ["Department Head", "CFO"]
            },
            "department_head": {
                "primary_approver": f"{department} Department Head",
                "backup_approver": "VP of " + department,
                "notification_email": f"{department.lower()}.head@company.com",
                "escalation_path": ["CFO"]
            },
            "cfo": {
                "primary_approver": "Chief Financial Officer",
                "backup_approver": "VP of Finance",
                "notification_email": "cfo@company.com",
                "escalation_path": ["CEO"]
            }
        }
        
        routing_info = approval_routing.get(approval_level, {})
        
        conn.close()
        
        return {
            "success": True,
            "approval_level": approval_level,
            "employee_name": employee_name,
            "employee_department": department,
            **routing_info
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
    




if __name__ == "__main__":
    test_cases = [
        {"amount": 250, "employee_id": 1, "category": "meal"},       # under $500 → Manager
        {"amount": 1500, "employee_id": 1, "category": "travel"},    # $500–$2000 → Department Head
        {"amount": 2500, "employee_id": 1, "category": "equipment"}  # >$2000 → CFO
    ]

    for claim in test_cases:
        result = determine_approval_level(
            amount=claim["amount"],
            employee_id=claim["employee_id"],
            category=claim["category"]
        )
        print("\n--- Test Claim ---")
        print(f"Amount: ${claim['amount']}, Category: {claim['category']}")
        print("Approval Result:")
        print(result)

        # Optional: check detailed routing info
        if result.get("success"):
            routing = get_approval_routing_details(
                approval_level=result["approval_level"],
                employee_id=claim["employee_id"]
            )
            print("Routing Details:")
            print(routing)