# OCR Amount Extraction Fix - Comprehensive Solutions

## Problem
Receipt with `PKR 4723` was being extracted as `$341` instead of the correct `4723.00`

## Root Causes Identified
1. **Tesseract OCR misreading** - Characters like PKR/Rs being misread
2. **Missing CLAHE enhancement** - Low image contrast not being enhanced
3. **Poor regex patterns** - Not handling PKR format (PKR4723, Rs. 4723, etc.)
4. **GPT not focusing on TOTAL** - Multiple numbers on receipt, GPT picking wrong one
5. **Missing currency detection** - PKR not supported, defaulting to USD
6. **No pre-processing** - Raw noisy OCR text sent directly to GPT

## Solutions Implemented

### 1. ✅ Enhanced Tesseract Preprocessing (`tools.py` - `extract_text_from_receipt()`)
- **Added CLAHE**: Contrast Limited Adaptive Histogram Equalization for brightness enhancement
- **Added Bilateral Filtering**: Noise reduction while preserving text edges
- **Added Morphological Operations**: CLOSE operation to fill small gaps
- **Added Adaptive Thresholding**: Better separation of text from background
- **Changed PSM mode**: From 4 (assume single column) to 6 (single block of text)
- **Changed OEM**: Added `--oem 3` for better neural network model

**Before:**
```python
threshold = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
custom_config = r'--psm 4'
```

**After:**
```python
clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
enhanced = clahe.apply(gray)
bilateral = cv2.bilateralFilter(enhanced, 9, 75, 75)
kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
morph = cv2.morphologyEx(bilateral, cv2.MORPH_CLOSE, kernel)
threshold = cv2.adaptiveThreshold(morph, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
custom_config = r'--psm 6 --oem 3'
```

### 2. ✅ Added PKR Currency Support
- **Updated currency detection** in `clean_monetary_values()`:
  - Default to PKR (most common for Pakistan)
  - Detect `PKR`, `Rs.`, `Rs ` formats
  - Infer from amount: amounts > 1000 likely PKR
  
- **Updated `APPROVAL_THRESHOLDS` in `agent.py`**:
  - USD: $500
  - INR: ₹42,000
  - **PKR: ₹150,000** (new)

### 3. ✅ Improved Regex Patterns (`clean_monetary_values()`)
- Handles `PKR4723` → `4723`
- Handles `Rs. 4723` → `4723`
- Handles `4,723.00` → `4723.00` (thousands separator)
- Handles `$245.50` → `245.50`
- Handles `₹4513.10` → `4513.10`

**Key patterns:**
```python
text = re.sub(r'PKR\s*(\d+)', r'\1', text, flags=re.IGNORECASE)
text = re.sub(r'Rs\s*\.?\s*(\d+)', r'\1', text, flags=re.IGNORECASE)
text = re.sub(r'[\$₹]\s*(\d+(?:\.\d{2})?)', r'\1', text)
```

### 4. ✅ Added OCR Pre-Processing for GPT (`preprocess_ocr_text_for_gpt()`)
New function to clean OCR output before sending to GPT:
- Remove extra whitespace and empty lines
- Fix common OCR errors (| → l, O → 0, S → 5)
- Normalize currency spacing (remove/add spaces)
- Standardize PKR/Rs representations
- Enhance TOTAL keywords for GPT focus
- Print debug output for visibility

```python
text = re.sub(r'Rs\s*\.', 'Rs.', text)
text = re.sub(r'(?<![A-Z])P(?=[KR0-9])', 'PKR', text)
text = re.sub(r'(?i)(total|grand\s*total|amount\s*due)', lambda m: m.group(1).upper(), text)
```

### 5. ✅ Enhanced GPT Prompt (`structure_receipt_data()`)
- **Explicit instruction**: "Extract TOTAL AMOUNT PAID (not subtotal, not tax alone)"
- **Keywords to look for**: TOTAL, GRAND TOTAL, AMOUNT DUE, PAYABLE, NET TOTAL
- **Clear examples**: "If you see PKR 4723, extract as 4723.00"
- **Currency priority**: Explicit PKR support
- **Strict format**: "ONLY JSON, no markdown, no explanations"

**Key instruction:**
```
CRITICAL AMOUNT INSTRUCTION:
- Look for keywords: "TOTAL", "GRAND TOTAL", "TOTAL AMOUNT", "AMOUNT DUE", "PAYABLE", "Net Total"
- Ignore: subtotals, tax lines, individual item prices
- Get the FINAL amount the customer paid
```

### 6. ✅ Added Debug Logging (`structure_receipt_data()`)
- Print GPT raw response
- Print parsed JSON fields
- Print date validation status
- Print amount validation with type checking
- Print "Amount validation: OK" or error message

```python
print(f"[DEBUG] PARSED JSON:")
print(f"  - merchant_name: {structured_data.get('merchant_name')}")
print(f"  - total_amount: {structured_data.get('total_amount')} (type: {type(structured_data.get('total_amount'))})")
```

### 7. ✅ Updated Response Models
- Changed default currency from "USD" to "PKR"
- Updated all currency descriptions to include PKR

### 8. ✅ Updated Frontend (`index.html`)
- Display `Rs ` for PKR
- Display `₹` for INR
- Display `$` for USD

## Data Flow After Fixes

```
1. Upload receipt (PKR 4723.00)
   ↓
2. Tesseract OCR with CLAHE/bilateral (improved quality)
   ↓
3. clean_monetary_values() detects PKR currency
   ↓
4. preprocess_ocr_text_for_gpt() cleans text, highlights TOTAL
   ↓
5. structure_receipt_data() sends clean text to GPT
   ↓
6. GPT extracts: {"total_amount": 4723.00, "currency": "PKR"}
   ↓
7. Validation checks amount is positive number
   ↓
8. Response displays: "Rs 4723.00" with PKR symbol
```

## Testing Checklist

- [ ] Upload receipt with `PKR 4723` → Should extract `4723.00`
- [ ] Upload receipt with `Rs. 2500` → Should extract `2500.00`
- [ ] Upload receipt with `$245.50` → Should extract `245.50`
- [ ] Upload receipt with `₹4513.10` → Should extract `4513.10`
- [ ] Check logs for `[DEBUG]` output showing extraction steps
- [ ] Verify currency symbol displays correctly in frontend

## Files Modified

1. **`tools.py`**
   - Enhanced `extract_text_from_receipt()` with CLAHE/bilateral
   - Added `preprocess_ocr_text_for_gpt()` function
   - Updated `clean_monetary_values()` for PKR support
   - Enhanced GPT prompt for amount extraction
   - Added debug logging

2. **`agent.py`**
   - Added PKR to `APPROVAL_THRESHOLDS` and `CURRENCY_SYMBOLS`

3. **`response_models.py`**
   - Changed default currency to "PKR"

4. **`server_structured.py`**
   - Updated currency detection logic

5. **`static/index.html`**
   - Updated currency symbol display logic

## Expected Improvement

**Before:** `PKR 4723` → Extracted as `$341` ❌
**After:** `PKR 4723` → Extracted as `4723.00 PKR` ✅

With all these fixes, the system should now:
- ✅ Correctly read PKR amounts (Tesseract improvement)
- ✅ Properly clean currency prefixes (Regex improvement)
- ✅ Pre-process text intelligently (OCR pre-processing)
- ✅ Focus GPT on TOTAL field (Prompt improvement)
- ✅ Validate extraction with logging (Debug improvement)
- ✅ Display correct symbol in response (Frontend improvement)
