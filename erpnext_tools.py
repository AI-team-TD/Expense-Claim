import os
import requests
from typing import Annotated, Optional
from pydantic import Field
from dotenv import load_dotenv
import logging

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

load_dotenv()

ERPNEXT_URL    = os.getenv("ERPNEXT_BASE_URL", "http://116.0.46.66:5011/api/method")
ERPNEXT_KEY    = os.getenv("ERPNEXT_API_KEY",  "e9101993c302d59")
ERPNEXT_SECRET = os.getenv("ERPNEXT_API_SECRET","27e57ea296b93d0")

HEADERS = {
    "Authorization": f"token {ERPNEXT_KEY}:{ERPNEXT_SECRET}",
    "Content-Type": "application/json"
}

logger.info(f"[ERPNEXT] Configured with URL: {ERPNEXT_URL}")

def get_erpnext_employee_budget(
    employee_id: Annotated[str, Field(description="ERPNext Employee ID e.g. HR-EMP-00001")]
) -> dict:
    """Fetch employee budget limits and used amounts from ERPNext."""
    try:
        r = requests.get(
            f"{ERPNEXT_URL}/expense_manager.api.get_employee_expenses",
            headers=HEADERS,
            params={"employee": employee_id},
            timeout=10
        )
        data = r.json().get("message", {})
        if data.get("success"):
            return {"success": True, "employee_id": employee_id, "budgets": data["expenses"]}
        return {"success": False, "error": data.get("error", "No record found")}
    except Exception as e:
        return {"success": False, "error": str(e)}

def update_erpnext_status(
    request_id: Annotated[str, Field(description="ERPNext Request ID e.g. REQ-2026-00001")],
    status:     Annotated[str, Field(description="One of: approved, rejected, error, in progress")],
    category:   Annotated[Optional[str], Field(description="Expense category e.g. meal, travel")] = None,
    amount:     Annotated[Optional[float], Field(description="Expense amount")] = None,
    reason: str = None
) -> dict:
    """Update the Request History status in ERPNext."""
    try:
        payload = {"request_id": request_id, "status": status}
        if category: payload["category"] = category
        if amount:   payload["amount"]   = amount
        if reason: payload["reason"] = reason
        r = requests.post(
            f"{ERPNEXT_URL}/expense_manager.api.update_request_status",
            headers=HEADERS,
            json=payload,
            timeout=10
        )
        data = r.json().get("message", {})
        if data.get("success"):
            return {"success": True, "request_id": request_id, "status": status}
        return {"success": False, "error": data.get("error")}
    except Exception as e:
        return {"success": False, "error": str(e)}

def deduct_erpnext_budget(
    employee_id: Annotated[str, Field(description="ERPNext Employee ID e.g. HR-EMP-00001")],
    category:    Annotated[str, Field(description="Category: meal, travel, office_supplies, medical, parking, other")],
    amount:      Annotated[float, Field(description="Amount to deduct from budget")]
) -> dict:
    """
    Deduct approved expense from employee budget in ERPNext. APPROVED only.
    
    This function:
    1. Calls ERPNext API to deduct the amount from employee's budget
    2. Returns remaining budget after deduction
    3. Should only be called for APPROVED expenses
    """
    try:
        logger.info(f"[BUDGET_DEDUCT] Starting budget deduction:")
        logger.info(f"[BUDGET_DEDUCT]   Employee ID: {employee_id}")
        logger.info(f"[BUDGET_DEDUCT]   Category: {category}")
        logger.info(f"[BUDGET_DEDUCT]   Amount: {amount}")
        
        # Prepare payload
        payload = {
            "employee": employee_id,
            "category": category,
            "amount": amount
        }
        logger.info(f"[BUDGET_DEDUCT] Payload: {payload}")
        
        # Make API call
        endpoint = f"{ERPNEXT_URL}/expense_manager.api.update_employee_budget"
        logger.info(f"[BUDGET_DEDUCT] Calling endpoint: {endpoint}")
        
        r = requests.post(
            endpoint,
            headers=HEADERS,
            json=payload,
            timeout=10
        )
        
        logger.info(f"[BUDGET_DEDUCT] Response status code: {r.status_code}")
        logger.debug(f"[BUDGET_DEDUCT] Response headers: {r.headers}")
        logger.debug(f"[BUDGET_DEDUCT] Response body: {r.text}")
        
        data = r.json().get("message", {})
        logger.info(f"[BUDGET_DEDUCT] Parsed response: {data}")
        
        if data.get("success"):
            details = data.get("details", [{}])[0]
            remaining = details.get("remaining", "N/A")
            logger.info(f"[BUDGET_DEDUCT] ✅ Success! Remaining budget: {remaining}")
            return {
                "success":   True,
                "employee":  employee_id,
                "category":  category,
                "deducted":  amount,
                "remaining": remaining
            }
        
        error_msg = data.get("error", "Unknown error")
        logger.error(f"[BUDGET_DEDUCT] ❌ ERPNext returned error: {error_msg}")
        return {"success": False, "error": error_msg}
        
    except requests.exceptions.Timeout:
        error = "Request timeout (10s)"
        logger.error(f"[BUDGET_DEDUCT] ❌ {error}")
        return {"success": False, "error": error}
    except requests.exceptions.ConnectionError as e:
        error = f"Connection error: {str(e)}"
        logger.error(f"[BUDGET_DEDUCT] ❌ {error}")
        return {"success": False, "error": error}
    except Exception as e:
        error = str(e)
        logger.error(f"[BUDGET_DEDUCT] ❌ Exception: {error}", exc_info=True)
        return {"success": False, "error": error}


def save_receipt_hash_to_erpnext(
    request_id: Annotated[str, Field(description="ERPNext Request ID")],
    receipt_hash: Annotated[str, Field(description="Image hash value")]
) -> dict:
    """Save receipt hash to Request History for duplicate detection."""
    try:
        import frappe
        
        payload = {
            "doctype": "Request History",
            "name": request_id,
            "receipt_hash": receipt_hash
        }
        
        r = requests.post(
            f"{ERPNEXT_URL}/frappe.client.set_value",
            headers=HEADERS,
            json=payload,
            timeout=10
        )
        
        if r.status_code == 200:
            return {"success": True}
        return {"success": False, "error": r.text}
    except Exception as e:
        return {"success": False, "error": str(e)}