# Copyright (c) 2026, Transdata and contributors
# For license information, please see license.txt

import frappe
from frappe import _
import requests


@frappe.whitelist()
def create_request(employee, receipt_image):
    """
    API 1: Create a new reimbursement request
    Endpoint: /api/method/expense_manager.api.create_request
    
    FLOW:
    1. Create Request History record in ERPNext
    2. Call Python engine to process receipt (OCR → fraud → policy → routing)
    3. Engine updates status back via update_request_status()
    4. Return request_id to frontend
    """
    try:
        # Create new Request History record
        doc = frappe.get_doc({
            "doctype": "Request History",
            "employee": employee,
            "receipt_image": receipt_image,
            "status": "in progress"
        })
        doc.insert(ignore_permissions=True)
        frappe.db.commit()
        
        # ── CALL ENGINE TO PROCESS RECEIPT ──────────────────────────
        # WHY: Agent extracts OCR, detects fraud, checks policy, routes approval
        # THEN agent calls update_request_status() to sync results back to ERPNext
        
        ENGINE_URL = frappe.conf.get("engine_url", "http://127.0.0.1:8000")
        
        try:
            # Convert receipt_image to proper format if needed
            image_data = receipt_image
            if not image_data.startswith("data:image"):
                image_data = f"data:image/jpeg;base64,{image_data}"
            
            # Call engine endpoint
            response = requests.get(
                f"{ENGINE_URL}/process-expense",
                params={
                    "employee_id": employee,
                    "request_id": doc.name,
                    "image": image_data
                },
                timeout=30
            )
            
            engine_result = response.json()
            
            if not engine_result.get("success"):
                frappe.log_error(
                    f"Engine processing failed: {engine_result.get('error', 'Unknown error')}",
                    "Create Request - Engine Error"
                )
                # Update doc status to error
                doc.status = "error"
                doc.save(ignore_permissions=True)
            
        except Exception as engine_error:
            frappe.log_error(
                f"Engine call failed: {str(engine_error)}",
                "Create Request - Engine Connection Error"
            )
            # Update doc status to error but continue
            doc.status = "error"
            doc.save(ignore_permissions=True)
        
        return {
            "success": True,
            "request_id": doc.name,
            "message": "Request created and sent to engine for processing"
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Create Request Error")
        return {
            "success": False,
            "error": str(e)
        }


@frappe.whitelist(allow_guest=False)
def update_request_status(request_id, status, category=None, amount=None):
    """
    API 2: Update request status
    Endpoint: /api/method/expense_manager.api.update_request_status
    
    Called by: Python engine after processing
    Updates: Request History record with status, category, amount
    """
    try:
        # Validate status
        valid_statuses = ["in progress", "error", "rejected", "approved"]
        if status not in valid_statuses:
            return {
                "success": False,
                "error": f"Invalid status. Must be one of: {', '.join(valid_statuses)}"
            }
        
        # Update Request History
        doc = frappe.get_doc("Request History", request_id)
        doc.status = status
        
        # Update category and amount if provided
        if category:
            doc.category = category
        if amount:
            doc.amount = amount
            
        doc.save(ignore_permissions=True)
        frappe.db.commit()
        
        return {
            "success": True,
            "request_id": request_id,
            "status": status,
            "message": "Request status updated successfully"
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Update Request Status Error")
        return {
            "success": False,
            "error": str(e)
        }


@frappe.whitelist(allow_guest=False)
def update_employee_budget(employee, category, amount):
    """
    API 3: Update employee expense budget (add to 'used' amount)
    Endpoint: /api/method/expense_manager.api.update_employee_budget
    
    Called by: Python engine when claim is approved
    Updates: Employee Expenses record with deducted budget
    """
    try:
        # Parse categories (split by / or comma)
        categories = [cat.strip() for cat in category.replace(',', '/').split('/')]
        
        # Validate categories
        valid_categories = ["meal", "travel", "office_supplies", "medical", "parking", "other"]
        for cat in categories:
            if cat not in valid_categories:
                return {
                    "success": False,
                    "error": f"Invalid category '{cat}'. Must be one of: {', '.join(valid_categories)}"
                }
        
        # Get or create Employee Expenses record
        expense_name = frappe.db.exists("Employee Expenses", {"employee": employee})
        
        if expense_name:
            expense_doc = frappe.get_doc("Employee Expenses", expense_name)
        else:
            # Create new record if doesn't exist
            expense_doc = frappe.get_doc({
                "doctype": "Employee Expenses",
                "employee": employee
            })
            expense_doc.insert(ignore_permissions=True)
        
        # Split amount equally across all categories
        amount_per_category = float(amount) / len(categories)
        
        results = []
        for cat in categories:
            # Update the 'used' amount for each category
            field_name = f"{cat}_used"
            current_used = expense_doc.get(field_name) or 0
            new_used = current_used + amount_per_category
            
            expense_doc.set(field_name, new_used)
            
            # Get total for comparison
            total_field = f"{cat}_total"
            total = expense_doc.get(total_field) or 0
            remaining = total - new_used
            
            results.append({
                "category": cat,
                "amount_added": amount_per_category,
                "total_used": new_used,
                "total_budget": total,
                "remaining": remaining
            })
        
        expense_doc.save(ignore_permissions=True)
        frappe.db.commit()
        
        return {
            "success": True,
            "employee": employee,
            "categories": categories,
            "total_amount": amount,
            "amount_per_category": amount_per_category,
            "details": results,
            "message": "Employee budget updated successfully"
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Update Employee Budget Error")
        return {
            "success": False,
            "error": str(e)
        }


@frappe.whitelist(allow_guest=False)
def get_employee_expenses(employee):
    """
    API 4: Get employee expense data
    Endpoint: /api/method/expense_manager.api.get_employee_expenses
    
    Called by: Python engine to check available budget before approval
    Returns: Current budget usage for all categories
    """
    try:
        expense_name = frappe.db.exists("Employee Expenses", {"employee": employee})
        
        if not expense_name:
            return {
                "success": False,
                "error": "No expense record found for this employee"
            }
        
        doc = frappe.get_doc("Employee Expenses", expense_name)
        
        return {
            "success": True,
            "employee": employee,
            "expenses": {
                "meal": {"total": doc.meal_total or 0, "used": doc.meal_used or 0, "remaining": (doc.meal_total or 0) - (doc.meal_used or 0)},
                "travel": {"total": doc.travel_total or 0, "used": doc.travel_used or 0, "remaining": (doc.travel_total or 0) - (doc.travel_used or 0)},
                "office_supplies": {"total": doc.office_supplies_total or 0, "used": doc.office_supplies_used or 0, "remaining": (doc.office_supplies_total or 0) - (doc.office_supplies_used or 0)},
                "medical": {"total": doc.medical_total or 0, "used": doc.medical_used or 0, "remaining": (doc.medical_total or 0) - (doc.medical_used or 0)},
                "parking": {"total": doc.parking_total or 0, "used": doc.parking_used or 0, "remaining": (doc.parking_total or 0) - (doc.parking_used or 0)},
                "other": {"total": doc.other_total or 0, "used": doc.other_used or 0, "remaining": (doc.other_total or 0) - (doc.other_used or 0)}
            }
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Get Employee Expenses Error")
        return {"success": False, "error": str(e)}
