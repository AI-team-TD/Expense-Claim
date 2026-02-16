from typing import Annotated
from pydantic import Field
import pytesseract
from PIL import Image
import cv2
import numpy as np
import os
import json
import sqlite3
from openai import OpenAI
from dotenv import load_dotenv
from typing import Annotated
from pydantic import Field
from datetime import datetime, timedelta
from category_classifier import classify_expense_category
load_dotenv()

# TOOL 1: Upload Receipt Image
def upload_receipt_image(
    employee_id: Annotated[int, Field(description="Employee ID who is submitting the claim")],
    image_path: Annotated[str, Field(description="Path to the uploaded receipt image file")]
) -> dict:
    """
    TOOL 1: Upload and save receipt image.
    Returns the saved file path and employee info.
    """
    try:
        # Create uploads folder if not exists
        uploads_folder = "uploads"
        os.makedirs(uploads_folder, exist_ok=True)
        
        # Generate filename
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        ext = os.path.splitext(image_path)[1]
        save_path = os.path.join(uploads_folder, f"receipt_emp{employee_id}_{timestamp}{ext}")
        
        # Copy image to uploads folder
        import shutil
        shutil.copy(image_path, save_path)
        
        return {
            "success": True,
            "employee_id": employee_id,
            "saved_path": save_path,
            "message": f"Receipt uploaded for employee {employee_id}"
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# TOOL 2: Extract Text from Receipt using OCR
def extract_text_from_receipt(
    image_path: Annotated[str, Field(description="Path to the receipt image")]
) -> dict:
    """
    TOOL 2: Extract raw text from receipt image using Tesseract OCR.
    Applies CLAHE contrast enhancement and bilateral filtering for better quality.
    Returns the extracted text.
    """
    try:
        # Read image
        image = cv2.imread(image_path)

        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # ==================== STEP 1: CLAHE Enhancement ====================
        # Contrast Limited Adaptive Histogram Equalization
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        
        # ==================== STEP 2: Bilateral Filtering ====================
        # Reduces noise while preserving edges (better for text)
        bilateral = cv2.bilateralFilter(enhanced, 9, 75, 75)
        
        # ==================== STEP 3: Morphological Operations ====================
        # Clean up small noise
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
        morph = cv2.morphologyEx(bilateral, cv2.MORPH_CLOSE, kernel)
        
        # ==================== STEP 4: Thresholding ====================
        # Apply adaptive thresholding for better separation
        threshold = cv2.adaptiveThreshold(
            morph, 255, 
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            11, 2
        )

        # Convert to PIL Image
        pil_image = Image.fromarray(threshold)

        # Extract text with PSM 6 (single block of text)
        custom_config = r'--psm 6 --oem 3'
        text = pytesseract.image_to_string(pil_image, config=custom_config)

        # Post-process extracted text to clean monetary values
        cleaned_text, currency = clean_monetary_values(text)

        return {
            "success": True,
            "raw_text": cleaned_text,
            "currency": currency,
            "image_path": image_path
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# import cv2
# import numpy as np

# def extract_text_from_receipt(
#     image_path: Annotated[str, Field(description="Path to the receipt image")]
# ) -> dict:
#     """
#     TOOL 2: Extract raw text from receipt image using GPT-4 Vision.
#     Falls back to Tesseract if Vision API fails.
#     Returns the extracted text.
#     """
#     try:
#         # Try GPT-4 Vision first (more accurate for receipts)
#         vision_result = extract_text_with_vision(image_path)
#         if vision_result.get("success"):
#             return vision_result
        
#         # Fallback to Tesseract
#         print("[WARN] Vision OCR failed, falling back to Tesseract")
#         return extract_text_with_tesseract(image_path)
#     except Exception as e:
#         return {"success": False, "error": str(e)}


def extract_text_with_tesseract(image_path: str) -> dict:
    """
    Fallback: Extract text from receipt using Tesseract OCR.
    """
    try:
        # Read image
        image = cv2.imread(image_path)

        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # Apply thresholding
        threshold = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]

        # Convert to PIL Image
        pil_image = Image.fromarray(threshold)

        # Extract text
        custom_config = r'--psm 4'
        text = pytesseract.image_to_string(pil_image, config=custom_config)

        # Post-process extracted text to clean monetary values
        cleaned_text = clean_monetary_values(text)

        return {
            "success": True,
            "raw_text": cleaned_text,
            "image_path": image_path,
            "ocr_method": "tesseract"
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

        
def clean_monetary_values(text: str) -> tuple:
    """
    Clean and validate monetary values in the extracted text.
    - Replace commas with periods for decimals.
    - Remove invalid characters from amounts.
    - Detect currency (USD $, INR ₹, or PKR)
    
    Returns: (cleaned_text, detected_currency)
    """
    import re

    # ==================== STEP 1: Detect Currency ====================
    currency = "PKR"  # Default to PKR (most common for Pakistan)
    
    # Check for explicit currency indicators
    if "$" in text or "USD" in text:
        currency = "USD"
    elif "₹" in text or "Rs" in text.upper() or "INR" in text:
        currency = "INR"
    elif "PKR" in text or "Rs." in text:
        currency = "PKR"
    else:
        # Infer from amount: very large numbers likely PKR
        amount_match = re.search(r'[\$₹]?(\d{4,})', text)
        if amount_match:
            amount = float(amount_match.group(1))
            if amount > 1000:  # Amounts > 1000 likely PKR, not USD
                currency = "PKR"
    
    # ==================== STEP 2: Clean Amount Formats ====================
    
    # Handle PKR4723 format (currency before/after number, no space)
    text = re.sub(r'PKR\s*(\d+)', r'\1', text, flags=re.IGNORECASE)
    text = re.sub(r'Rs\s*\.?\s*(\d+)', r'\1', text, flags=re.IGNORECASE)
    
    # Replace commas with periods in monetary values (4,723 → 4.723)
    # But be careful: 4,723.00 should stay, but 4,723 alone needs to be 4723
    text = re.sub(r'(\d+),(\d{2})(?!\d)', r'\1.\2', text)  # 4,723.00 → 4.723.00
    
    # Now clean up the dot-separated thousands: 4.723.00 → 4723.00
    # This regex removes dots that are NOT followed by exactly 2 digits at end
    text = re.sub(r'(\d)\.(\d{3})(\D|$)', r'\1\2\3', text)
    
    # Handle $ or ₹ symbols in various positions
    # Format: $4723.10 or 4723.10$ or ₹4723
    text = re.sub(r'[\$₹]\s*(\d+(?:\.\d{2})?)', r'\1', text)
    text = re.sub(r'(\d+(?:\.\d{2})?)\s*[\$₹]', r'\1', text)
    
    # Remove invalid characters (letters) from amounts
    text = re.sub(r'(\d+\.\d+)[a-zA-Z]*', r'\1', text)
    text = re.sub(r'(\d+)[a-zA-Z]([a-zA-Z]+)', r'\1', text)  # Remove text between numbers

    return text, currency


def preprocess_ocr_text_for_gpt(text: str) -> str:
    """
    Pre-process OCR text to remove noise and formatting issues before sending to GPT.
    This helps GPT better understand the receipt structure.
    """
    import re
    
    # Remove extra whitespace and newlines
    text = re.sub(r'\n\s*\n', '\n', text)  # Remove empty lines
    text = re.sub(r'[ \t]+', ' ', text)     # Remove extra spaces/tabs
    
    # Clean up common OCR errors
    text = text.replace('|', 'l')           # OCR mistakes pipe for letter l
    text = text.replace('O', '0')           # Sometimes reads O as 0 (be careful with context)
    text = text.replace('S', '5')           # Sometimes reads S as 5
    text = text.replace('l', '1')           # Sometimes reads l as 1 (in amounts)
    
    # Fix spacing around currency symbols
    text = re.sub(r'\s+([PKR₹$Rs])', r'\1', text)  # Remove space before currency
    text = re.sub(r'([PKR₹$Rs])\s+', r'\1 ', text)  # Normalize space after currency
    
    # Normalize PKR/Rs representations
    text = re.sub(r'Rs\s*\.', 'Rs.', text)  # Rs. format
    text = re.sub(r'Rs(?!\.)(\s*\d)', r'Rs \1', text)  # Rs 4723 format
    text = re.sub(r'PKR\s*', 'PKR ', text)  # PKR 4723 format
    
    # Fix common OCR misreads in amounts (especially helpful for PKR)
    # If we see something like "P4723" it's likely "PKR 4723"
    text = re.sub(r'(?<![A-Z])P(?=[KR0-9])', 'PKR', text)
    
    # Enhance "TOTAL" keywords for GPT focus
    text = re.sub(r'(?i)(total|grand\s*total|amount\s*due|payable|net\s*total)', 
                  lambda m: m.group(1).upper(), text)
    
    print(f"[DEBUG] OCR TEXT BEFORE GPT:\n{text}\n")
    
    return text


# TOOL 3: Structure Receipt Data using ChatGPT

# def structure_receipt_data(
#     raw_text: Annotated[str, Field(description="Raw text extracted from receipt via OCR")]
# ) -> dict:
#     """
#     TOOL 3: Convert raw OCR text into structured JSON using OpenAI.
#     Returns structured data with merchant, date, amount, category.
#     """
#     try:
#         # ==================== PRE-PROCESS OCR TEXT ====================
#         cleaned_ocr_text = preprocess_ocr_text_for_gpt(raw_text)
        
#         client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
#         # Get current year for context
#         current_year = datetime.now().year
        
#         prompt = f"""
# You are an expert at reading receipts. Extract the TOTAL AMOUNT PAID (not subtotal, not tax alone).

# Receipt Text:
# ##Text starts##
# {cleaned_ocr_text}
# ##Text ends##

# CRITICAL AMOUNT INSTRUCTION:
# - Look for keywords: "TOTAL", "GRAND TOTAL", "TOTAL AMOUNT", "AMOUNT DUE", "PAYABLE", "Net Total"
# - Ignore: subtotals, tax lines, individual item prices
# - Get the FINAL amount the customer paid
# - If you see "PKR 4723", extract as 4723.00
# - If you see "Rs. 4723", extract as 4723.00
# - If you see "$245", extract as 245.00
# - Always return as decimal number (e.g., 4723.00 or 245.50)

# CRITICAL DATE INSTRUCTION:
# The current year is {current_year}. When parsing dates:
# - If you see "1/22/2026", convert to "2026-01-22"
# - If you see "01/22/2026", convert to "2026-01-22"
# - Always use YYYY-MM-DD format

# CRITICAL CURRENCY INSTRUCTION:
# - If receipt shows "$" or "USD", set currency to "USD"
# - If receipt shows "₹" or "Rs" or "rupee" or "INR", set currency to "INR"  
# - If receipt shows "PKR" or "Rs." (with period), set currency to "PKR"
# - If you see very large amounts (>1000), it's likely PKR, not USD
# - Default to PKR if currency is ambiguous

# STRICT JSON FORMAT - Return ONLY this exact format, nothing else:
# {{
#     "merchant_name": "exact store name from receipt",
#     "date_of_invoice": "YYYY-MM-DD" <THIS DATE SHOULD BE THE DATE OF INVOICE, WHEN IT WAS BUILD>,
#     "total_amount": 0.00,
#     "currency": "USD, INR, or PKR",
#     "category": "meal|travel|office_supplies|parking|medical|other"
# }}

# NO explanations, NO markdown, NO code blocks. ONLY JSON.
#         """
        
#         response = client.chat.completions.create(
#             model="gpt-4o-mini",
#             messages=[
#                 {"role": "system", "content": "You return only valid JSON, no markdown, no explanations. Pay special attention to date formatting."},
#                 {"role": "user", "content": prompt}
#             ],
#             temperature=0
#         )
        
#         json_text = response.choices[0].message.content.strip()
#         # Remove markdown if present
#         json_text = json_text.replace("```json", "").replace("```", "").strip()
        
#         print(f"\n[DEBUG] GPT RAW RESPONSE:\n{json_text}\n")
        
#         structured_data = json.loads(json_text)
        
#         print(f"[DEBUG] PARSED JSON:")
#         print(f"  - merchant_name: {structured_data.get('merchant_name')}")
#         print(f"  - date: {structured_data.get('date_of_invoice')}")
#         print(f"  - total_amount: {structured_data.get('total_amount')} (type: {type(structured_data.get('total_amount'))})")
#         print(f"  - currency: {structured_data.get('currency')}")
#         print(f"  - category: {structured_data.get('category')}\n")
        
#         # VALIDATION: Check if date is in correct format
#         if "date_of_invoice" in structured_data:
#             try:
#                 # Try to parse the date to validate format
#                 datetime.strptime(structured_data["date_of_invoice"], '%Y-%m-%d')
#                 print(f"[DEBUG] Date validation: OK")
#             except ValueError:
#                 print(f"[ERROR] Invalid date format from AI: {structured_data['date_of_invoice']}")
#                 return {
#                     "success": False,
#                     "error": f"AI returned invalid date format: {structured_data['date_of_invoice']}"
#                 }
        
#         # VALIDATION: Check if total_amount is valid number
#         if "total_amount" in structured_data:
#             try:
#                 amount = float(structured_data["total_amount"])
#                 if amount <= 0:
#                     print(f"[ERROR] Invalid amount: {amount}")
#                     return {
#                         "success": False,
#                         "error": f"AI returned invalid amount: {amount}"
#                     }
#                 print(f"[DEBUG] Amount validation: OK ({amount})")
#             except (ValueError, TypeError) as e:
#                 print(f"[ERROR] Cannot parse amount: {structured_data['total_amount']} - {e}")
#                 return {
#                     "success": False,
#                     "error": f"AI returned non-numeric amount: {structured_data['total_amount']}"
#                 }
        
#         return {
#             "success": True,
#             **structured_data
#         }
#     except Exception as e:
#         return {"success": False, "error": str(e)}

def structure_receipt_data(
    raw_text: Annotated[str, Field(description="Raw text extracted from receipt via OCR")]
) -> dict:
    """
    TOOL 3: Convert raw OCR text into structured JSON using OpenAI + BART classifier.
    """
    try:
        cleaned_ocr_text = preprocess_ocr_text_for_gpt(raw_text)
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        current_year = datetime.now().year
        
        # UPDATED PROMPT - Remove category from GPT (BART will handle it)
        prompt = f"""
Extract information from this receipt.

Receipt Text:
##Text starts##
{cleaned_ocr_text}
##Text ends##

CRITICAL INSTRUCTIONS:
- Extract MERCHANT NAME (clean up OCR errors: J0HAR → JOHAR)
- Extract DATE in YYYY-MM-DD format (current year is {current_year})
- Extract TOTAL AMOUNT (final amount paid, not subtotal)
- Extract CURRENCY (USD/INR/PKR)

STRICT JSON FORMAT - ONLY this, nothing else:
{{
    "merchant_name": "cleaned merchant name",
    "date": "YYYY-MM-DD",
    "total_amount": 0.00,
    "currency": "USD or INR or PKR"
}}

NO category field, NO markdown, NO explanations. ONLY JSON.
        """
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Return only valid JSON. No markdown, no explanations."},
                {"role": "user", "content": prompt}
            ],
            temperature=0
        )
        
        json_text = response.choices[0].message.content.strip()
        json_text = json_text.replace("```json", "").replace("```", "").strip()
        
        print(f"\n[DEBUG] GPT RAW RESPONSE:\n{json_text}\n")
        structured_data = json.loads(json_text)
        
        # ==================== USE BART TO CLASSIFY CATEGORY ====================
        merchant = structured_data.get("merchant_name", "")
        category_result = classify_expense_category(merchant, cleaned_ocr_text)
        
        if category_result["success"]:
            structured_data["category"] = category_result["category"]
            print(f"[DEBUG] BART classified as: {category_result['category']} ({category_result['confidence']:.2%} confidence)")
        else:
            # Fallback to "other" if BART fails
            structured_data["category"] = "other"
            print(f"[DEBUG] BART failed, using fallback: other")
        
        # Validate date format
        if "date" in structured_data:
            try:
                datetime.strptime(structured_data["date"], '%Y-%m-%d')
                print(f"[DEBUG] Date validation: OK")
            except ValueError:
                return {"success": False, "error": f"Invalid date: {structured_data['date']}"}
        
        # Validate amount
        if "total_amount" in structured_data:
            try:
                amount = float(structured_data["total_amount"])
                if amount <= 0:
                    return {"success": False, "error": f"Invalid amount: {amount}"}
                print(f"[DEBUG] Amount validation: OK ({amount})")
            except (ValueError, TypeError):
                return {"success": False, "error": f"Non-numeric amount: {structured_data['total_amount']}"}
        
        return {"success": True, **structured_data}
        
    except Exception as e:
        return {"success": False, "error": str(e)}


# TOOL 4: Check Budget & Policy Compliance
def check_budget_policy(
    employee_id: Annotated[str, Field(description="Employee ID e.g. HR-EMP-00001")],
    category: Annotated[str, Field(description="Expense category: meal, travel, office_supplies, medical, parking, other")],
    amount: Annotated[float, Field(description="Expense amount")]
) -> dict:
    """Check if expense is within ERPNext budget limits."""
    from erpnext_tools import get_erpnext_employee_budget
    
    # Get budget from ERPNext
    budget_result = get_erpnext_employee_budget(employee_id)
    
    if not budget_result.get("success"):
        return {"approved": False, "reason": f"Cannot fetch budget: {budget_result.get('error')}"}
    
    budgets = budget_result["budgets"]
    
    if category not in budgets:
        return {"approved": False, "reason": f"Invalid category: {category}"}
    
    remaining = budgets[category]["remaining"]
    
    if amount > remaining:
        return {
            "approved": False,
            "reason": f"Amount {amount:.2f} exceeds remaining budget {remaining:.2f}"
        }
    
    return {"approved": True, "reason": "Within budget"}



    
# def check_budget_policy(
#     employee_id: Annotated[int, Field(description="Employee ID")],
#     category: Annotated[str, Field(description="Expense category")],
#     amount: Annotated[float, Field(description="Expense amount")]
# ) -> dict:
#     """
#     TOOL 4: Check if expense is within budget and policy limits.
#     Returns True/False with reason.
#     """
#     try:
#         conn = sqlite3.connect('expense_tracker.db')
#         cursor = conn.cursor()

#         # Validate category name
#         valid_categories = [
#             "meal_budget", "travel_budget", "office_supplies_budget",
#             "parking_budget", "medical_budget", "other_budget"
#         ]
#         category_column = f"{category}_budget"

#         if category_column not in valid_categories:
#             return {
#                 "approved": False,
#                 "reason": f"Invalid category: {category}. Please check the category name."
#             }

#         # Log inputs for debugging
#         print(f"[DEBUG] Checking budget for Employee ID: {employee_id}, Category: {category}, Amount: {amount}")

#         # Get employee budget for this category
#         cursor.execute(f'''
#         SELECT {category_column} FROM employees WHERE employee_id = ?
#         ''', (employee_id,))
#         budget_row = cursor.fetchone()

#         if not budget_row:
#             return {
#                 "approved": False,
#                 "reason": f"Employee {employee_id} not found in database"
#             }

#         available_budget = budget_row[0]

#         # Get policy rules
#         cursor.execute('''
#         SELECT per_item_limit, receipt_required_above 
#         FROM policy_rules 
#         WHERE category = ?
#         ''', (category,))
#         policy_row = cursor.fetchone()

#         if not policy_row:
#             return {
#                 "approved": False,
#                 "reason": f"No policy found for category: {category}"
#             }

#         per_item_limit, receipt_required = policy_row

#         # Check 1: Within per-item limit
#         if amount > per_item_limit:
#             return {
#                 "approved": False,
#                 "reason": f"Amount ${amount:.2f} exceeds per-item limit of ${per_item_limit:.2f} for {category}"
#             }

#         # Check 2: Within budget
#         if amount > available_budget:
#             return {
#                 "approved": False,
#                 "reason": f"Amount ${amount:.2f} exceeds available budget of ${available_budget:.2f}"
#             }

#         conn.close()

#         # All checks passed
#         return {
#             "approved": True,
#             "reason": "Expense within policy and budget limits"
#         }
#     except Exception as e:
#         return {"approved": False, "reason": f"Error: {str(e)}"}


# TOOL 5: Update Claim Status in Database
import sqlite3

def update_claim_status(
    employee_id: Annotated[int, Field(description="Employee ID")],
    merchant_name: Annotated[str, Field(description="Merchant name")],
    transaction_date: Annotated[str, Field(description="Transaction date YYYY-MM-DD")],
    amount: Annotated[float, Field(description="Total amount")],
    category: Annotated[str, Field(description="Expense category")],
    approved: Annotated[bool, Field(description="Whether expense was approved")],
    receipt_hash: Annotated[str, Field(description="Receipt image hash")] = None,
    fraud_risk_level: Annotated[str, Field(description="Fraud risk level")] = "low",
    is_duplicate: Annotated[bool, Field(description="Is duplicate")] = False,
    date_validation_passed: Annotated[bool, Field(description="Date validation result")] = True,
    date_validation_reason: Annotated[str, Field(description="Date validation explanation")] = "Valid date",
    days_since_transaction: Annotated[int, Field(description="Days since receipt date")] = 0
) -> dict:
    """
    TOOL 5 (UPDATED): Insert expense claim into database with all validation results.
    
    Now includes:
    - Fraud detection data (receipt_hash, fraud_risk_level, is_duplicate)
    - Date validation data (date_validation_passed, date_validation_reason, days_since_transaction)
    
    Returns confirmation with claim ID.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        status = "approved" if approved else "rejected"
        
        # Insert with ALL validation fields
        cursor.execute('''
        INSERT INTO expense_claims 
        (employee_id, merchant_name, transaction_date, total_amount, category, status, 
         receipt_hash, fraud_risk_level, is_duplicate,
         date_validation_passed, date_validation_reason, days_since_transaction)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (employee_id, merchant_name, transaction_date, amount, category, status,
              receipt_hash, fraud_risk_level, is_duplicate,
              date_validation_passed, date_validation_reason, days_since_transaction))
        
        claim_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "claim_id": claim_id,
            "status": status,
            "message": f"Claim #{claim_id} created with status: {status}"
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

# ==================== TOOL 15: Validate Receipt Date ====================
def validate_receipt_date(
    transaction_date: Annotated[str, Field(description="Transaction date from receipt in YYYY-MM-DD format")]
) -> dict:
    """
    TOOL 15: Validate that receipt date is within acceptable claim period.
    """
    try:
        # Debugging: Log the transaction_date being validated
        print(f"[DEBUG] Validating transaction_date: {transaction_date}")

        # Parse the transaction date
        try:
            receipt_date = datetime.strptime(transaction_date, '%Y-%m-%d')
        except ValueError as e:
            print(f"[ERROR] Invalid date format: {transaction_date}")
            return {
                "is_valid": False,
                "reason": f"Invalid date format. Expected YYYY-MM-DD, got: {transaction_date}",
                "validation_type": "format_error"
            }

        # Get current date (no time component for clean comparison)
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        print(f"[DEBUG] Current date: {today.strftime('%Y-%m-%d')}")

        # Rule 1: Receipt cannot be from the future
        if receipt_date > today:
            days_in_future = (receipt_date - today).days
            print(f"[ERROR] Receipt date is in the future: {days_in_future} days ahead")
            return {
                "is_valid": False,
                "reason": f"Receipt date is {days_in_future} day(s) in the future. Future-dated receipts are not allowed.",
                "validation_type": "future_date",
                "receipt_date": transaction_date,
                "current_date": today.strftime('%Y-%m-%d')
            }

        # Rule 2: Receipt must be within claim period (90 days)
        claim_period_days = 90
        earliest_valid_date = today - timedelta(days=claim_period_days)
        print(f"[DEBUG] Earliest valid date: {earliest_valid_date.strftime('%Y-%m-%d')}")

        if receipt_date < earliest_valid_date:
            days_old = (today - receipt_date).days
            print(f"[ERROR] Receipt is too old: {days_old} days old")
            return {
                "is_valid": False,
                "reason": f"Receipt is {days_old} days old. Claims must be submitted within {claim_period_days} days.",
                "validation_type": "expired_claim_period",
                "receipt_date": transaction_date,
                "claim_period_days": claim_period_days,
                "earliest_valid_date": earliest_valid_date.strftime('%Y-%m-%d')
            }

        # All validation checks passed
        days_since_transaction = (today - receipt_date).days
        print(f"[DEBUG] Receipt date is valid: {days_since_transaction} days old")

        return {
            "is_valid": True,
            "reason": f"Receipt date is valid ({days_since_transaction} days old, within {claim_period_days}-day claim period)",
            "validation_type": "success",
            "receipt_date": transaction_date,
            "days_since_transaction": days_since_transaction,
            "claim_period_days": claim_period_days
        }

    except Exception as e:
        print(f"[ERROR] Exception during date validation: {str(e)}")
        return {
            "is_valid": False,
            "reason": f"Validation error: {str(e)}",
            "validation_type": "system_error"
        }


# ==================== OPTIONAL: Configure Claim Period ====================
def validate_receipt_date_custom_period(
    transaction_date: Annotated[str, Field(description="Transaction date from receipt in YYYY-MM-DD format")],
    claim_period_days: Annotated[int, Field(description="Maximum days allowed for claim submission")] = 90
) -> dict:
    """
    TOOL 15 (Alternative): Validate receipt date with configurable claim period.
    
    This version allows different claim periods for different categories if needed.
    For example: meal expenses might have 30-day period, travel might have 90-day period.
    """
    try:
        # Parse the transaction date
        try:
            receipt_date = datetime.strptime(transaction_date, '%Y-%m-%d')
        except ValueError as e:
            return {
                "is_valid": False,
                "reason": f"Invalid date format. Expected YYYY-MM-DD, got: {transaction_date}",
                "validation_type": "format_error"
            }
        
        # Get current date
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Rule 1: Cannot be future-dated
        if receipt_date > today:
            days_in_future = (receipt_date - today).days
            return {
                "is_valid": False,
                "reason": f"Receipt date is {days_in_future} day(s) in the future. Future-dated receipts are not allowed.",
                "validation_type": "future_date",
                "receipt_date": transaction_date
            }
        
        # Rule 2: Must be within claim period
        earliest_valid_date = today - timedelta(days=claim_period_days)
        
        if receipt_date < earliest_valid_date:
            days_old = (today - receipt_date).days
            return {
                "is_valid": False,
                "reason": f"Receipt is {days_old} days old. Claims must be submitted within {claim_period_days} days.",
                "validation_type": "expired_claim_period",
                "receipt_date": transaction_date,
                "claim_period_days": claim_period_days
            }
        
        # Valid
        days_since_transaction = (today - receipt_date).days
        
        return {
            "is_valid": True,
            "reason": f"Receipt date is valid ({days_since_transaction} days old, within {claim_period_days}-day claim period)",
            "validation_type": "success",
            "receipt_date": transaction_date,
            "days_since_transaction": days_since_transaction
        }
        
    except Exception as e:
        return {
            "is_valid": False,
            "reason": f"Validation error: {str(e)}",
            "validation_type": "system_error"
        }