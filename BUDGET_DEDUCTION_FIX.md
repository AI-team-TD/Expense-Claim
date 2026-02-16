# 🔍 BUDGET DEDUCTION NOT WORKING - ROOT CAUSE & FIX

## ❌ THE PROBLEM

After an expense is approved and processed, the **amount is NOT being deducted** from the employee's total budget in ERPNext. The `Employee Expense` document shows the same total even after approval.

## 🎯 ROOT CAUSES

### Root Cause #1: Agent Not Calling deduct_erpnext_budget()
The agent has the tool available, but **may not be calling it during processing**.

### Root Cause #2: deduct_erpnext_budget() Not in Tools List
Check if the agent is actually given access to this tool.

### Root Cause #3: ERPNext API Endpoint Issue
The `/expense_manager.api.update_employee_budget` endpoint might:
- Not exist in your ERPNext instance
- Require different parameters
- Return an error silently

### Root Cause #4: Missing request_id When Calling deduct_erpnext_budget
The function needs:
- `employee_id` (string, like "HR-EMP-00001")
- `category` (string, like "meal")
- `amount` (float, like 4513.10)

## ✅ THE FIX

### Step 1: Verify the Agent is Calling deduct_erpnext_budget()

The agent should have this in its instructions:

```python
f. deduct_erpnext_budget(employee_id, category, amount)
   WHY: Reduce employee's remaining budget in ERPNext.
   ONLY call this for APPROVED. Never for rejected.
```

**Where**: In `agent.py` line ~147 under "IF AUTO-APPROVED" section.

### Step 2: Verify the Tool is in the Agent's Tools List

```python
tools=[
    # ... other tools ...
    deduct_erpnext_budget,  # ← Must be here!
]
```

**Where**: In `agent.py` line ~234

### Step 3: Test the Deduction Function Directly

```bash
python test_budget_deduction.py
```

This will:
1. Get current budget
2. Attempt to deduct 4513.10
3. Get updated budget to verify

### Step 4: Enable Detailed Logging

Add logging to see if the function is being called:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def deduct_erpnext_budget(...):
    logger.info(f"[DEDUCT_BUDGET] Called with: employee_id={employee_id}, category={category}, amount={amount}")
    # ... rest of function
    logger.info(f"[DEDUCT_BUDGET] Response: {data}")
```

### Step 5: Check ERPNext Endpoint

Visit this URL in your ERPNext instance to verify the endpoint exists:

```
http://116.0.46.66:5011/api/method/expense_manager.api.update_employee_budget
```

If it returns 404, the endpoint doesn't exist and needs to be created in ERPNext.

### Step 6: Verify API Credentials

Check `.env` file:

```
ERPNEXT_API_KEY=e9101993c302d59
ERPNEXT_API_SECRET=27e57ea296b93d0
```

Test authentication:

```bash
curl -H "Authorization: token e9101993c302d59:27e57ea296b93d0" \
  http://116.0.46.66:5011/api/method/frappe.client.get \
  -d '{"doctype":"Employee","name":"HR-EMP-00001"}'
```

Should return employee data, not 401 error.

## 🔧 IMPLEMENTATION CHECKLIST

- [ ] **Verify tool is called**: Add logging to `deduct_erpnext_budget()` and check server logs
- [ ] **Check agent tools list**: Confirm `deduct_erpnext_budget` is in the tools array
- [ ] **Test function directly**: Run `python test_budget_deduction.py`
- [ ] **Verify ERPNext endpoint**: Check if `/api/method/expense_manager.api.update_employee_budget` exists
- [ ] **Test API auth**: Verify credentials work with test curl command
- [ ] **Monitor logs**: Watch for `[DEDUCT_BUDGET]` messages when processing expenses

## 📋 FLOW DIAGRAM

```
User submits expense receipt
    ↓
Server calls agent.process_expense_claim()
    ↓
Agent extracts data via OCR
    ↓
Agent checks fraud/policy
    ↓
IF APPROVED:
    ├─ Call update_claim_status()
    ├─ Call update_erpnext_status()  ← Updates status in ERPNext
    ├─ Call deduct_erpnext_budget()  ← ⚠️ THIS IS WHERE BUDGET SHOULD BE REDUCED
    ├─ Call track_expense_pattern()
    └─ Return success
    ↓
Server builds structured response
    ↓
Return to user
    ↓
User sees "APPROVED" status
```

## 🧪 DEBUGGING STEPS

### 1. Check if deduct_erpnext_budget is being called

Add this to `erpnext_tools.py`:

```python
import logging
logger = logging.getLogger(__name__)

def deduct_erpnext_budget(...):
    logger.debug(f"[BUDGET_DEDUCT] Starting with employee={employee_id}, category={category}, amount={amount}")
    try:
        r = requests.post(...)
        logger.debug(f"[BUDGET_DEDUCT] Response status: {r.status_code}")
        logger.debug(f"[BUDGET_DEDUCT] Response: {r.json()}")
        # ... rest
    except Exception as e:
        logger.error(f"[BUDGET_DEDUCT] Error: {str(e)}")
```

### 2. Check server logs for the function call

```bash
# Watch logs in real-time
tail -f /var/log/uvicorn.log | grep BUDGET_DEDUCT

# Or check if it's mentioned in console output
```

### 3. Test with a sample employee

Modify `test_budget_deduction.py` with a real employee ID and run it:

```bash
python test_budget_deduction.py
```

### 4. Check ERPNext Request History

In ERPNext, go to:
```
Home → Expense Manager → Request History
```

Look for your submitted expense and check:
- Is the status "Approved"?
- Is the amount showing in the employee's expense total?
- Check the custom fields for budget deduction status

## 🚨 COMMON ISSUES & SOLUTIONS

| Issue | Solution |
|-------|----------|
| Function not called at all | Check if tool is in agent.tools list |
| API returns 404 | The endpoint doesn't exist in ERPNext - needs to be created |
| API returns 401 | Check API credentials in .env |
| Function returns error but doesn't show it | Add better error logging |
| Status is "Approved" but budget not deducted | Function not called - check logs |
| Amount deducted but not showing | ERPNext display issue - check database directly |

## 📞 SUPPORT

If still not working:
1. Check `.env` credentials are correct
2. Verify ERPNext endpoint exists
3. Enable debug logging in `erpnext_tools.py`
4. Run `test_budget_deduction.py` to test directly
5. Check ERPNext server logs for errors
6. Verify the `update_employee_budget` method exists in ERPNext

---

**Next Steps**: After confirming the function is being called, verify ERPNext is properly updating the budget field.
