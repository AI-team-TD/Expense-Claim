
from pydantic import BaseModel, Field
from typing import List, Optional

# ==================== STRUCTURED OUTPUT MODELS ====================

class ClaimDetails(BaseModel):
    """Claim identification and basic info"""
    claim_id: int = Field(description="Unique claim identifier")
    employee_id: int = Field(description="Employee who submitted claim")
    employee_name: Optional[str] = Field(default=None, description="Employee name")
    merchant_name: str = Field(description="Merchant/vendor name")
    transaction_date: str = Field(description="Receipt date YYYY-MM-DD")
    total_amount: float = Field(description="Claim amount")
    currency: str = Field(default="PKR", description="Currency code: USD, INR, or PKR")
    category: str = Field(description="Expense category")


class ValidationResult(BaseModel):
    """Validation checks status"""
    date_valid: bool = Field(description="Receipt date within 90 days")
    date_reason: Optional[str] = Field(default=None, description="Date validation explanation")
    days_since_transaction: Optional[int] = Field(default=None, description="Age of receipt in days")
    ocr_success: bool = Field(description="Text extraction successful")
    fields_complete: bool = Field(description="All required fields present")


class PolicyCheck(BaseModel):
    """Policy compliance results"""
    compliant: bool = Field(description="Overall policy compliance")
    within_limit: bool = Field(description="Within per-item limit")
    within_budget: bool = Field(description="Within budget")
    policy_reason: Optional[str] = Field(default=None, description="Policy check explanation")


class FraudDetection(BaseModel):
    """Fraud detection results"""
    is_duplicate: bool = Field(description="Receipt already submitted")
    risk_level: str = Field(description="Fraud risk: low, medium, high")
    anomaly_count: int = Field(default=0, description="Number of anomalies detected")
    anomalies: Optional[List[str]] = Field(default=None, description="List of anomaly messages")


class RoutingDecision(BaseModel):
    """Approval routing information"""
    decision: str = Field(description="auto_approved, requires_manager_review, returned_to_employee")
    status: str = Field(description="approved, pending_review, returned")
    approval_level: Optional[str] = Field(default=None, description="manager, department_head, cfo")
    approver_role: Optional[str] = Field(default=None, description="Role of required approver")
    sla_hours: Optional[int] = Field(default=None, description="SLA deadline in hours")
    reason: str = Field(description="Routing decision explanation")


class PaymentInfo(BaseModel):
    """Payment scheduling details"""
    payment_scheduled: bool = Field(description="Payment has been scheduled")
    payment_date: Optional[str] = Field(default=None, description="Expected payment date")
    payment_reference: Optional[str] = Field(default=None, description="Payment reference number")


class ExpenseProcessingResponse(BaseModel):
    """
    Complete structured response for expense claim processing.
    Based on Microsoft Agent Framework structured output pattern.
    """
    success: bool = Field(description="Overall processing success")
    message: str = Field(description="Human-readable summary")
    
    claim_details: ClaimDetails = Field(description="Claim identification and details")
    validation: ValidationResult = Field(description="Validation check results")
    policy: PolicyCheck = Field(description="Policy compliance results")
    fraud: FraudDetection = Field(description="Fraud detection results")
    routing: RoutingDecision = Field(description="Approval routing decision")
    payment: Optional[PaymentInfo] = Field(default=None, description="Payment information if auto-approved")
    
    next_steps: str = Field(description="What happens next")
    
    class Config:
        """Pydantic configuration"""
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Expense claim processed successfully",
                "claim_details": {
                    "claim_id": 45,
                    "employee_id": 5,
                    "employee_name": "John Doe",
                    "merchant_name": "Starbucks",
                    "transaction_date": "2026-01-28",
                    "total_amount": 245.00,
                    "category": "meal"
                },
                "validation": {
                    "date_valid": True,
                    "date_reason": "Receipt date valid (2 days old)",
                    "days_since_transaction": 2,
                    "ocr_success": True,
                    "fields_complete": True
                },
                "policy": {
                    "compliant": True,
                    "within_limit": True,
                    "within_budget": True,
                    "policy_reason": "All policy checks passed"
                },
                "fraud": {
                    "is_duplicate": False,
                    "risk_level": "low",
                    "anomaly_count": 0,
                    "anomalies": []
                },
                "routing": {
                    "decision": "requires_manager_review",
                    "status": "pending_review",
                    "approval_level": "manager",
                    "approver_role": "Manager",
                    "sla_hours": 24,
                    "reason": "Amount $245 requires Manager approval"
                },
                "payment": None,
                "next_steps": "Manager will review within 24 hours"
            }
        }