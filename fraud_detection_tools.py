from typing import Annotated, List, Dict
from pydantic import Field
import imagehash
from PIL import Image
import sqlite3
import os
from datetime import datetime, timedelta
from openai import OpenAI
from dotenv import load_dotenv
import json

load_dotenv()

# ==================== TOOL 6: Calculate Image Hash ====================
def calculate_image_hash(
    image_path: Annotated[str, Field(description="Path to the receipt image")]
) -> dict:
    """
    TOOL 6: Calculate perceptual hash of receipt image for duplicate detection.
    Uses dHash (difference hash) algorithm.
    Returns the hash value as a string.
    """
    try:
        # Load image
        image = Image.open(image_path)
        
        # Calculate perceptual hash using dHash (difference hash)
        # dHash is robust to minor changes but detects duplicates
        dhash = imagehash.dhash(image)
        
        # Convert to string for storage
        hash_value = str(dhash)
        
        return {
            "success": True,
            "image_hash": hash_value,
            "image_path": image_path
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ==================== TOOL 7: Check for Duplicate Receipts ====================
def check_duplicate_receipts(
    image_hash: Annotated[str, Field(description="Hash value of current receipt image")],
    employee_id: Annotated[str, Field(description="Employee ID")]
) -> dict:
    """
    TOOL 7: Check if this receipt has been submitted before in ERPNext.
    Compares image hashes using Hamming distance (< 5 = likely duplicate).
    """
    try:
        import requests
        import os
        from dotenv import load_dotenv
        import logging
        
        load_dotenv()
        logger = logging.getLogger(__name__)
        
        ERPNEXT_URL = os.getenv("ERPNEXT_BASE_URL", "http://116.0.46.66:5011/api/method")
        ERPNEXT_KEY = os.getenv("ERPNEXT_API_KEY", "e9101993c302d59")
        ERPNEXT_SECRET = os.getenv("ERPNEXT_API_SECRET", "27e57ea296b93d0")
        
        HEADERS = {
            "Authorization": f"token {ERPNEXT_KEY}:{ERPNEXT_SECRET}",
            "Content-Type": "application/json"
        }
        
        logger.info(f"[DUP] Employee: {employee_id}, Hash: {image_hash[:16]}...")
        
        # Query Expense Claim DocType
        # r = requests.get(
        #     f"{ERPNEXT_URL}/Expense Claim",
        #     headers=HEADERS,
        #     params={
        #         "filters": [["employee", "=", employee_id]],
        #         "fields": ["name", "employee", "expense_claims"],
        #         "limit_page_length": 500
        #     },
        #     timeout=10
        # )

        r = requests.get(
            f"{ERPNEXT_URL}/frappe.client.get_list",
            params={
                "doctype": "Request History",
                "filters": json.dumps([["employee", "=", employee_id]]),
                "fields": json.dumps(["name", "employee", "receipt_hash"]),
                "limit_page_length": 500
            },
            timeout=10
        )
        doctype_data = r.json().get("data", [])
        logger.info(f"[DUP] Found {len(doctype_data)} expense docs")
        
        # Collect all hashes from previous claims
        previous_hashes = {}
        for claim_doc in doctype_data:
            if claim_doc.get("expense_claims"):
                for exp_claim in claim_doc.get("expense_claims", []):
                    prev_hash = exp_claim.get("receipt_hash") or exp_claim.get("image_hash")
                    if prev_hash:
                        previous_hashes[prev_hash] = {
                            "claim_id": claim_doc.get("name"),
                            "merchant": exp_claim.get("merchant_name"),
                            "date": exp_claim.get("date"),
                            "amount": exp_claim.get("amount")
                        }

        
        
        logger.info(f"[DUP] Found {len(previous_hashes)} previous hashes")
        
        if not previous_hashes:
            return {"is_duplicate": False, "reason": "No previous claims found"}
        
        # Method 1: Exact match
        if image_hash in previous_hashes:
            claim_info = previous_hashes[image_hash]
            logger.warning(f"[DUP] ⚠️ EXACT MATCH: {claim_info['claim_id']}")
            return {
                "is_duplicate": True,
                "reason": f"Exact duplicate of claim #{claim_info['claim_id']}",
                "matching_claim": {
                    "claim_id": claim_info["claim_id"],
                    "merchant": claim_info["merchant"],
                    "date": claim_info["date"],
                    "amount": claim_info["amount"],
                    "similarity_score": "100.0%"
                }
            }
        
        # Method 2: Hamming distance comparison
        try:
            current_hash = imagehash.hex_to_hash(image_hash)
        except:
            logger.warning(f"[DUP] Could not parse current hash")
            return {"is_duplicate": False}
        
        for prev_hash_str, claim_info in previous_hashes.items():
            try:
                prev_hash = imagehash.hex_to_hash(prev_hash_str)
                distance = current_hash - prev_hash
                
                if distance < 5:
                    logger.warning(f"[DUP] ⚠️ SIMILAR: {claim_info['claim_id']}, distance={distance}")
                    return {
                        "is_duplicate": True,
                        "reason": f"Similar to claim #{claim_info['claim_id']}",
                        "matching_claim": {
                            "claim_id": claim_info["claim_id"],
                            "merchant": claim_info["merchant"],
                            "date": claim_info["date"],
                            "amount": claim_info["amount"],
                            "similarity_score": f"{((64-distance)/64)*100:.1f}%"
                        }
                    }
            except:
                continue
        
        logger.info(f"[DUP] ✅ No duplicates found")
        return {"is_duplicate": False, "reason": "No duplicate receipts found"}
        
    except Exception as e:
        logger.error(f"[DUP] Error: {str(e)}")
        return {"is_duplicate": False, "error": str(e)}


# ==================== TOOL 8: Analyze Spending Patterns ====================
def analyze_spending_patterns(
    employee_id: Annotated[int, Field(description="Employee ID")],
    merchant_name: Annotated[str, Field(description="Current merchant name")],
    amount: Annotated[float, Field(description="Current transaction amount")],
    category: Annotated[str, Field(description="Expense category")]
) -> dict:
    """
    TOOL 8: Analyze employee's spending patterns for anomalies.
    Checks:
    - Same merchant frequency (more than 5 times in 30 days)
    - Amount spikes (3x average)
    - Multiple claims same day
    Returns a JSON string of anomalies.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Get date 30 days ago
        thirty_days_ago = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        
        anomalies = []
        
        # Check 1: Same merchant frequency
        cursor.execute('''
        SELECT COUNT(*) FROM expense_claims
        WHERE employee_id = ? 
        AND merchant_name = ?
        AND transaction_date >= ?
        ''', (employee_id, merchant_name, thirty_days_ago))
        
        merchant_count = cursor.fetchone()[0]
        if merchant_count >= 5:
            anomalies.append({
                "type": "high_merchant_frequency",
                "severity": "medium",
                "message": f"Employee has claimed from '{merchant_name}' {merchant_count} times in last 30 days"
            })
        
        # Check 2: Amount spike (compare to average)
        cursor.execute('''
        SELECT AVG(total_amount) FROM expense_claims
        WHERE employee_id = ?
        AND category = ?
        AND transaction_date >= ?
        ''', (employee_id, category, thirty_days_ago))
        
        avg_amount = cursor.fetchone()[0]
        if avg_amount and amount > (avg_amount * 3):
            anomalies.append({
                "type": "amount_spike",
                "severity": "high",
                "message": f"Amount {amount:.2f} is 3x higher than average {avg_amount:.2f} for {category}"
            })
        
        # Check 3: Multiple claims today
        today = datetime.now().strftime('%Y-%m-%d')
        cursor.execute('''
        SELECT COUNT(*) FROM expense_claims
        WHERE employee_id = ?
        AND DATE(created_at) = ?
        ''', (employee_id, today))
        
        claims_today = cursor.fetchone()[0]
        if claims_today >= 3:
            anomalies.append({
                "type": "multiple_claims_today",
                "severity": "medium",
                "message": f"Employee has already submitted {claims_today} claims today"
            })
        
        conn.close()
        
        # Return as JSON string for better agent compatibility
        return {
            "has_anomalies": len(anomalies) > 0,
            "anomalies": json.dumps(anomalies),  # Convert to JSON string
            "anomaly_count": len(anomalies)
        }
        
    except Exception as e:
        return {
            "has_anomalies": False,
            "anomalies": "[]",
            "error": str(e)
        }


# ==================== TOOL 9: AI-Powered Fraud Assessment ====================
def ai_fraud_assessment(
    merchant_name: Annotated[str, Field(description="Merchant name")],
    amount: Annotated[float, Field(description="Transaction amount")],
    category: Annotated[str, Field(description="Expense category")],
    raw_receipt_text: Annotated[str, Field(description="Raw OCR text from receipt")],
    anomalies: Annotated[str, Field(description="JSON string of anomalies")] = "[]" 
) -> dict:
    """
    TOOL 9: Use AI to assess overall fraud risk based on all available data.
    Returns risk level: low, medium, high.
    """
    try:
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
        # Parse anomalies - handle both string and edge cases
        try:
            if not anomalies or anomalies.strip() == "":
                anomalies_list = []
            else:
                anomalies_list = json.loads(anomalies)
        except json.JSONDecodeError:
            print(f"[WARNING] Could not parse anomalies JSON: {anomalies}")
            anomalies_list = []
        
        # Create human-readable anomaly summary
        if anomalies_list:
            anomaly_summary = "\n".join([f"- {a.get('type', 'unknown')}: {a.get('message', 'No message')}" for a in anomalies_list])
        else:
            anomaly_summary = "No anomalies detected"
        
        prompt = f"""
You are a fraud detection specialist. Assess the fraud risk for this expense claim.

Receipt Information:
- Merchant: {merchant_name}
- Amount: ${amount}
- Category: {category}

Raw Receipt Text (first 500 chars):
{raw_receipt_text[:500]}

Detected Anomalies:
{anomaly_summary}

Return ONLY a JSON object with this exact format:
{{
    "risk_level": "low",
    "confidence": 85,
    "reasoning": "brief explanation here",
    "requires_review": false
}}

Risk Guidelines:
- Low: No anomalies, receipt looks genuine, reasonable amount
- Medium: Minor anomalies, unusual patterns, or high amount
- High: Multiple anomalies, suspicious merchant, or receipt tampering suspected

Remember: Return ONLY valid JSON, no markdown, no explanations.
"""
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a fraud detection expert. Return only valid JSON, no markdown formatting."},
                {"role": "user", "content": prompt}
            ],
            temperature=0
        )
        
        json_text = response.choices[0].message.content.strip()
        
        # Remove markdown code blocks if present
        json_text = json_text.replace("```json", "").replace("```", "").strip()
        
        # Parse the JSON response
        fraud_assessment = json.loads(json_text)
        
        # Validate the response structure
        required_keys = {"risk_level", "confidence", "reasoning", "requires_review"}
        if not required_keys.issubset(fraud_assessment.keys()):
            raise ValueError(f"Invalid response structure. Missing keys: {required_keys - fraud_assessment.keys()}")
        
        return {
            "success": True,
            "risk_level": fraud_assessment["risk_level"],
            "confidence": fraud_assessment["confidence"],
            "reasoning": fraud_assessment["reasoning"],
            "requires_review": fraud_assessment["requires_review"]
        }
        
    except json.JSONDecodeError as e:
        print(f"[ERROR] JSON Decode Error in ai_fraud_assessment: {str(e)}")
        print(f"[ERROR] Response was: {json_text if 'json_text' in locals() else 'No response'}")
        return {
            "success": False,
            "error": f"JSON parsing error: {str(e)}",
            "risk_level": "medium",
            "confidence": 50,
            "reasoning": "AI assessment failed due to parsing error",
            "requires_review": True
        }
    except Exception as e:
        print(f"[ERROR] Exception in ai_fraud_assessment: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "risk_level": "medium",
            "confidence": 50,
            "reasoning": "AI assessment failed due to technical error",
            "requires_review": True
        }