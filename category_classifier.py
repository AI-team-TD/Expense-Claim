"""
category_classifier.py
Uses BART zero-shot classification to accurately determine expense category.

WHY: Fixes OCR misclassification issues (e.g., pharmacy → "other" instead of "medical")
"""

from transformers import pipeline
from typing import Annotated
from pydantic import Field

# Load BART classifier once at startup (not per request)
print("[CATEGORY CLASSIFIER] Loading BART model...")
classifier = pipeline(
    "zero-shot-classification",
    model="facebook/bart-large-mnli",
    device=0  # CPU (use 0 for GPU)
)
print("[CATEGORY CLASSIFIER] Model loaded successfully")


def classify_expense_category(
    merchant_name: Annotated[str, Field(description="Merchant/store name")],
    ocr_text: Annotated[str, Field(description="Full receipt text from OCR")]
) -> dict:
    """
    Use BART to classify expense category with high accuracy.
    
    Returns category + confidence score.
    """
    try:
        # Combine merchant name + OCR text for better context
        text = f"{merchant_name} {ocr_text[:500]}"  # First 500 chars
        
        # Categories matching your system
        categories = [
            "medical",           # Pharmacy, clinic, hospital, medicine
            "meal",             # Restaurant, food, cafe, dining
            "travel",           # Gas, taxi, transport, hotel
            "office_supplies",  # Stationery, printing, supplies
            "parking",          # Parking lot, parking fee
            "other"            # Everything else
        ]
        
        result = classifier(
            text,
            candidate_labels=categories,
            multi_label=False
        )
        
        predicted_category = result["labels"][0]
        confidence = result["scores"][0]
        
        print(f"[CLASSIFIER] Predicted: {predicted_category} (confidence: {confidence:.2%})")
        
        return {
            "success": True,
            "category": predicted_category,
            "confidence": confidence,
            "all_scores": dict(zip(result["labels"], result["scores"]))
        }
        
    except Exception as e:
        print(f"[CLASSIFIER ERROR] {str(e)}")
        return {
            "success": False,
            "category": "other",  # Fallback
            "error": str(e)
        }