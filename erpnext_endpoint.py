import base64
import tempfile
import os
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional
from agent import process_expense_claim

router = APIRouter()

class ProcessExpenseRequest(BaseModel):
    employee_id: str
    request_id: str
    image: str
    budget: Optional[dict] = None  # Budget data from ERPNext

@router.post("/process-expense")
async def process_expense(request: ProcessExpenseRequest):
    temp_path = None
    try:
        # Decode base64 image
        if "," in request.image:
            image_data = request.image.split(",")[1]
        else:
            image_data = request.image

        image_bytes = base64.b64decode(image_data)

        with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg", prefix=f"receipt_{request.employee_id}_") as tmp:
            tmp.write(image_bytes)
            temp_path = tmp.name

        print(f"[ENGINE] Received: emp={request.employee_id} req={request.request_id}")
        print(f"[ENGINE] Budget data: {request.budget is not None}")

        # Run agent
        result = await process_expense_claim(
            employee_id=request.employee_id,
            receipt_path=temp_path,
            request_id=request.request_id
        )

        return JSONResponse(content={
            "success": result.get("success", False),
            "message": result.get("message", ""),
            "employee_id": request.employee_id,
            "request_id": request.request_id
        })

    except Exception as e:
        print(f"[ENGINE ERROR] {str(e)}")
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)