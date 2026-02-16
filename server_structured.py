"""
FastAPI Server with Structured Output
Following Microsoft Agent Framework patterns
"""

from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from response_models import ExpenseProcessingResponse
import os
import logging
import json

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Expense Automation with Structured Output")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global exception handler for validation errors
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Log and handle validation errors"""
    logger.error(f"[VALIDATION_ERROR] {request.method} {request.url.path}")
    logger.error(f"[VALIDATION_ERROR] Errors: {json.dumps(exc.errors(), indent=2)}")
    logger.error(f"[VALIDATION_ERROR] Body: {await request.body()}")
    
    return JSONResponse(
        status_code=422,
        content={
            "detail": exc.errors(),
            "body": str(await request.body())[:200]
        },
    )

# Middleware to log all requests
@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"[REQUEST] {request.method} {request.url.path}")
    logger.info(f"[CONTENT-TYPE] {request.headers.get('content-type', 'not specified')}")
    
    try:
        response = await call_next(request)
        logger.info(f"[RESPONSE] {request.method} {request.url.path} -> {response.status_code}")
        return response
    except Exception as e:
        logger.error(f"[ERROR] {request.method} {request.url.path} -> {type(e).__name__}: {str(e)}")
        raise

# Serve static files
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve HTML form"""
    with open("static/index.html", "r") as f:
        return f.read()

@app.post("/debug-test")
async def debug_test(request: Request):
    """Debug endpoint to test form submission"""
    try:
        form = await request.form()
        logger.info(f"[DEBUG_TEST] Form keys: {list(form.keys())}")
        logger.info(f"[DEBUG_TEST] Form data: {dict(form)}")
        
        return {
            "success": True,
            "form_keys": list(form.keys()),
            "employee_id": form.get("employee_id"),
            "receipt_filename": form.get("receipt").filename if form.get("receipt") else None
        }
    except Exception as e:
        logger.error(f"[DEBUG_TEST_ERROR] {str(e)}", exc_info=True)
        return {"success": False, "error": str(e)}

@app.post("/process-expense")
async def process_expense(request: Request):
    """
    Process expense claim with structured JSON response.
    Based on Microsoft Agent Framework structured output pattern.
    """
    logger.info(f"[REQUEST_START] POST /process-expense")
    
    try:
        # Parse form data manually
        form = await request.form()
        logger.info(f"[FORM_RECEIVED] Keys: {list(form.keys())}")
        
        employee_id_str = form.get("employee_id")
        receipt = form.get("receipt")
        
        logger.info(f"[FORM_DATA] employee_id={employee_id_str}, receipt={receipt}")
        
        # Validate employee_id
        if not employee_id_str:
            logger.error("[VALIDATION_ERROR] Missing employee_id")
            return JSONResponse(
                status_code=422,
                content={"detail": "employee_id is required"}
            )
        
        # Convert employee_id to int
        try:
            employee_id_int = int(employee_id_str)
            logger.info(f"[CONVERSION_OK] employee_id converted to {employee_id_int}")
        except (ValueError, TypeError) as e:
            logger.error(f"[CONVERSION_ERROR] Cannot convert '{employee_id_str}' to int: {e}")
            return JSONResponse(
                status_code=422,
                content={"detail": f"employee_id must be an integer, got '{employee_id_str}'"}
            )
        
        # Validate receipt
        if not receipt:
            logger.error("[VALIDATION_ERROR] Missing receipt file")
            return JSONResponse(
                status_code=422,
                content={"detail": "receipt file is required"}
            )
        
        if employee_id_int <= 0:
            logger.error(f"[VALIDATION_ERROR] Invalid employee_id: {employee_id_int}")
            return JSONResponse(
                status_code=422,
                content={"detail": "employee_id must be positive"}
            )
        
        # Save uploaded file
        temp_dir = "temp_uploads"
        os.makedirs(temp_dir, exist_ok=True)
        temp_file_path = os.path.join(temp_dir, receipt.filename)
        
        logger.info(f"[FILE_SAVE] Saving receipt to {temp_file_path}")
        
        with open(temp_file_path, "wb") as buffer:
            content = await receipt.read()
            buffer.write(content)
        
        logger.info(f"[FILE_SAVED] Receipt saved successfully ({len(content)} bytes)")
        
        logger.info(f"[AGENT_CALL] Calling process_expense_claim(employee_id={employee_id_int}, receipt={temp_file_path})")
        
        # Import and call agent
        from agent import process_expense_claim
        
        result = await process_expense_claim(employee_id_int, temp_file_path)
        
        logger.info(f"[AGENT_RESULT] {result}")
        
        # Extract text from AgentResponse object if needed
        if hasattr(result, 'text'):
            result = {
                "success": True,
                "message": result.text
            }
        
        # Clean up
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)
            logger.info(f"[CLEANUP] Removed temporary file")
        
        logger.info(f"[BUILD_RESPONSE] Building structured response")
        
        # Parse agent result into structured response
        structured_response = build_structured_response(result, employee_id_int)
        
        logger.info(f"[SUCCESS] Response built successfully")
        
        # Return as JSON instead of response_model to avoid validation
        return JSONResponse(
            status_code=200,
            content=structured_response.model_dump()
        )
        
    except HTTPException as http_exc:
        logger.error(f"[HTTP_ERROR] {http_exc.detail}", exc_info=True)
        return JSONResponse(
            status_code=http_exc.status_code,
            content={"detail": http_exc.detail}
        )
    except Exception as e:
        logger.error(f"[EXCEPTION] {type(e).__name__}: {str(e)}", exc_info=True)
        
        # Return error response as JSON
        error_details = {
            "success": False,
            "message": f"Server error: {str(e)}",
            "error_type": type(e).__name__,
            "claim_details": {
                "claim_id": 0,
                "employee_id": employee_id_int if 'employee_id_int' in locals() else 0,
                "merchant_name": "N/A",
                "transaction_date": "2026-01-01",
                "total_amount": 0.0,
                "category": "error"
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
            "next_steps": "Contact support and resubmit"
        }
        
        return JSONResponse(
            status_code=500,
            content=error_details
        )


def build_structured_response(agent_result: dict, employee_id: int) -> ExpenseProcessingResponse:
    """
    Convert agent text response to structured JSON.
    Parses the agent's message to extract structured data.
    """
    message_text = agent_result.get("message", "")
    
    # Parse message for key information
    # Example: "✅ APPROVED — Claim ID: 45, Amount: $245.00..."
    
    import re
    
    # Extract claim ID
    claim_id_match = re.search(r'Claim ID:?\s*#?(\d+)', message_text)
    claim_id = int(claim_id_match.group(1)) if claim_id_match else 0
    
    # Extract amount (with or without $, ₹, or Rs)
    amount_match = re.search(r'[Rs\$₹]*\s*([\d,]+\.?\d*)', message_text)
    amount = float(amount_match.group(1).replace(',', '')) if amount_match else 0.0
    
    # Detect currency from message
    currency = "PKR"  # Default to PKR
    if "$" in message_text or "USD" in message_text.upper():
        currency = "USD"
    elif "₹" in message_text or "INR" in message_text.upper():
        currency = "INR"
    elif "Rs" in message_text or "PKR" in message_text.upper():
        currency = "PKR"
    elif amount > 1000:
        # Large amounts likely PKR
        currency = "PKR"
    
    # Determine status from message
    if "APPROVED" in message_text or "✅" in message_text:
        status = "approved"
        decision = "auto_approved"
        success = True
    elif "PENDING" in message_text or "⏳" in message_text:
        status = "pending_review"
        decision = "requires_manager_review"
        success = True
    elif "RETURNED" in message_text or "❌" in message_text:
        status = "returned"
        decision = "returned_to_employee"
        success = False
    else:
        status = "unknown"
        decision = "unknown"
        success = False
    
    # Build structured response using Pydantic model
    from response_models import (
        ClaimDetails, ValidationResult, PolicyCheck, 
        FraudDetection, RoutingDecision, PaymentInfo
    )
    
    merchant_name = extract_value(message_text, r'Merchant:?\s*([^\n,]+)') or "Unknown"
    transaction_date = extract_value(message_text, r'Date:?\s*([\d-]+)') or "2026-01-01"
    category = extract_value(message_text, r'Category:?\s*(\w+)') or "unknown"
    risk_level = extract_value(message_text, r'risk:?\s*(\w+)') or "low"
    approval_level = extract_value(message_text, r'(Manager|Department Head|CFO)')
    
    return ExpenseProcessingResponse(
        success=success,
        message=message_text,
        claim_details=ClaimDetails(
            claim_id=claim_id,
            employee_id=employee_id,
            merchant_name=merchant_name,
            transaction_date=transaction_date,
            total_amount=amount,
            currency=currency,
            category=category
        ),
        validation=ValidationResult(
            date_valid="date" not in message_text.lower() or "valid" in message_text.lower(),
            ocr_success=True,
            fields_complete=True
        ),
        policy=PolicyCheck(
            compliant="policy" not in message_text.lower() or "compliant" in message_text.lower(),
            within_limit=True,
            within_budget=True
        ),
        fraud=FraudDetection(
            is_duplicate="duplicate" in message_text.lower(),
            risk_level=risk_level,
            anomaly_count=0
        ),
        routing=RoutingDecision(
            decision=decision,
            status=status,
            approval_level=approval_level,
            reason=extract_value(message_text, r'Reason:?\s*([^\n]+)') or message_text[:200]
        ),
        next_steps=extract_next_steps(message_text, status)
    )


def extract_value(text: str, pattern: str) -> str:
    """Extract value using regex pattern"""
    import re
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(1).strip() if match else None


def extract_next_steps(message: str, status: str) -> str:
    """Generate next steps based on status"""
    if status == "approved":
        return "Payment will be processed on the scheduled date. You will receive a confirmation email."
    elif status == "pending_review":
        return "Your claim is under review. Approver will review within 24-72 hours. You will be notified of the decision."
    elif status == "returned":
        return "Please review the feedback, make necessary corrections, and resubmit your claim."
    else:
        return "Contact support if you need assistance."


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)