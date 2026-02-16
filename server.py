from fastapi import FastAPI, File, UploadFile, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
import asyncio
import os
import re
from agent import process_expense_claim
from erpnext_endpoint import router



app = FastAPI(title="Advanced Expense Automation System")
app.include_router(router)

# Serve static files (HTML form)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main HTML form"""
    with open("static/index.html", "r") as f:
        return f.read()



@app.post("/process-expense")
async def process_expense(
    employee_id: int = Form(...),
    receipt: UploadFile = File(...)
):
    """
    API endpoint that receives form data and processes the expense claim.
    Returns structured JSON response.
    """
    try:
        # Save uploaded file temporarily
        temp_dir = "temp_uploads"
        os.makedirs(temp_dir, exist_ok=True)
        
        temp_file_path = os.path.join(temp_dir, receipt.filename)
        
        with open(temp_file_path, "wb") as buffer:
            content = await receipt.read()
            buffer.write(content)
        
        # Process the expense claim using the AI Agent
        result = await process_expense_claim(employee_id, temp_file_path)
        
        # Clean up temp file
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)
        
        # Check if result is successful
        if result.get("success"):
            # Parse the message to create structured response
            message = result.get("message", "")
            structured_response = parse_agent_message(message, employee_id)
            
            return JSONResponse(structured_response)
        else:
            # Return error in structured format
            error_response = {
                "success": False,
                "message": result.get("message", "Unknown error"),
                "claim_details": {
                    "claim_id": 0,
                    "employee_id": employee_id,
                    "merchant_name": "N/A",
                    "transaction_date": "N/A",
                    "total_amount": 0.0,
                    "category": "N/A"
                },
                "validation": {
                    "date_valid": False,
                    "ocr_success": False,
                    "fields_complete": False
                },
                "policy": {
                    "compliant": False,
                    "within_limit": False,
                    "within_budget": False
                },
                "fraud": {
                    "is_duplicate": False,
                    "risk_level": "unknown",
                    "anomaly_count": 0
                },
                "routing": {
                    "decision": "returned_to_employee",
                    "status": "error",
                    "reason": result.get("message", "Unknown error")
                },
                "next_steps": "Please fix the error and try again"
            }
            return JSONResponse(error_response, status_code=400)
    
    except Exception as e:
        print(f"[ERROR] Server exception: {str(e)}")
        import traceback
        traceback.print_exc()
        
        return JSONResponse({
            "success": False,
            "message": f"Server error: {str(e)}",
            "claim_details": {
                "claim_id": 0,
                "employee_id": employee_id,
                "merchant_name": "N/A",
                "transaction_date": "N/A",
                "total_amount": 0.0,
                "category": "N/A"
            },
            "validation": {
                "date_valid": False,
                "ocr_success": False,
                "fields_complete": False
            },
            "policy": {
                "compliant": False,
                "within_limit": False,
                "within_budget": False
            },
            "fraud": {
                "is_duplicate": False,
                "risk_level": "unknown",
                "anomaly_count": 0
            },
            "routing": {
                "decision": "returned_to_employee",
                "status": "error",
                "reason": str(e)
            },
            "next_steps": "Contact support"
        }, status_code=500)

@app.get("/process-expense")
async def process_expense_from_erpnext(
    employee_id: str,
    request_id: str,
    image: str
):
    """ERPNext calls this GET endpoint after create_request()"""
    temp_path = None
    try:
        
        if "," in image:
            image_data = image.split(",")[1]
        else:
            image_data = image

        image_bytes = base64.b64decode(image_data)

        with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
            tmp.write(image_bytes)
            temp_path = tmp.name

        print(f"[ERPNEXT] emp={employee_id} req={request_id}")

        result = await process_expense_claim(
            employee_id=employee_id,
            receipt_path=temp_path,
            request_id=request_id
        )

        return JSONResponse(content={
            "success": result.get("success", False),
            "message": result.get("message", ""),
            "employee_id": employee_id,
            "request_id": request_id
        })

    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)



def parse_agent_message(message: str, employee_id: int) -> dict:
    """
    Parse agent's text response into structured JSON.
    Extracts key information using regex patterns.
    """

    
    # Extract claim ID
    claim_id_match = re.search(r'Claim ID:?\s*#?(\d+)', message)
    claim_id = int(claim_id_match.group(1)) if claim_id_match else 0
    
    # Extract amount
    amount_match = re.search(r'\$(\d+(?:,\d{3})*\.?\d*)', message)
    amount = float(amount_match.group(1).replace(',', '')) if amount_match else 0.0
    
    # Determine status
    if "✅" in message or "APPROVED" in message.upper():
        success = True
        status = "approved"
        decision = "auto_approved"
    elif "⏳" in message or "PENDING" in message.upper():
        success = True
        status = "pending_review"
        decision = "requires_manager_review"
    elif "❌" in message or "RETURNED" in message.upper():
        success = False
        status = "returned"
        decision = "returned_to_employee"
    else:
        success = False
        status = "error"
        decision = "unknown"
    
    # Extract payment date if present
    payment_date_match = re.search(r'Payment scheduled on (\d{4}-\d{2}-\d{2})', message)
    payment_date = payment_date_match.group(1) if payment_date_match else None
    
    # Check for duplicate
    is_duplicate = "duplicate" in message.lower()
    
    # Check for date issues
    date_expired = "date" in message.lower() and ("expired" in message.lower() or "old" in message.lower())
    
    # Determine next steps
    if status == "approved":
        next_steps = "Payment will be processed on the scheduled date. You will receive a confirmation email."
    elif status == "pending_review":
        next_steps = "Your claim is under review. Approver will review within 24-72 hours. You will be notified."
    else:
        next_steps = "Please review the feedback and make necessary corrections before resubmitting."
    
    # Build structured response
    return {
        "success": success,
        "message": message,
        "claim_details": {
            "claim_id": claim_id,
            "employee_id": employee_id,
            "merchant_name": extract_field(message, r'Merchant:?\s*([^\n,]+)') or "Unknown",
            "transaction_date": extract_field(message, r'Date:?\s*(\d{4}-\d{2}-\d{2})') or "Unknown",
            "total_amount": amount,
            "category": extract_field(message, r'Category:?\s*(\w+)') or "Unknown"
        },
        "validation": {
            "date_valid": not date_expired,
            "date_reason": "Receipt date valid" if not date_expired else "Receipt date expired",
            "days_since_transaction": 0,
            "ocr_success": True,
            "fields_complete": True
        },
        "policy": {
            "compliant": "policy" not in message.lower() or "compliant" in message.lower(),
            "within_limit": True,
            "within_budget": True,
            "policy_reason": "Policy checks passed" if success else "Policy violation detected"
        },
        "fraud": {
            "is_duplicate": is_duplicate,
            "risk_level": "high" if is_duplicate else "low",
            "anomaly_count": 1 if is_duplicate else 0,
            "anomalies": ["Duplicate receipt detected"] if is_duplicate else []
        },
        "routing": {
            "decision": decision,
            "status": status,
            "approval_level": extract_field(message, r'(Manager|Department Head|CFO)'),
            "approver_role": extract_field(message, r'(Manager|Department Head|CFO)'),
            "sla_hours": 24 if "PENDING" in message else None,
            "reason": extract_reason(message)
        },
        "payment": {
            "payment_scheduled": payment_date is not None,
            "payment_date": payment_date,
            "payment_reference": None
        } if payment_date else None,
        "next_steps": next_steps
    }


def extract_field(text: str, pattern: str) -> str:
    """Extract field using regex pattern"""
    import re
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(1).strip() if match else None


def extract_reason(message: str) -> str:
    """Extract the main reason from message"""
    import re
    reason_match = re.search(r'Reason:?\s*([^\n]+)', message, re.IGNORECASE)
    if reason_match:
        return reason_match.group(1).strip()
    

    lines = message.split('\n')
    for line in lines:
        if line.strip() and not line.startswith('EXPENSE'):
            return line.strip()[:200]
    
    return message[:200]


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5012)