from typing import Annotated
from pydantic import Field
import sqlite3
from datetime import datetime, timedelta
import json

# ==================== TOOL 13: Track Expense Pattern ====================
def track_expense_pattern(
    employee_id: Annotated[int, Field(description="Employee ID")],
    category: Annotated[str, Field(description="Expense category")],
    amount: Annotated[float, Field(description="Expense amount")],
    merchant_name: Annotated[str, Field(description="Merchant name")]
) -> dict:
    """
    TOOL 13: Update employee expense patterns for future anomaly detection.
    Calculates running averages and typical merchants.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Create or update employee pattern table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS employee_patterns (
            pattern_id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER,
            category TEXT,
            avg_amount REAL,
            max_amount REAL,
            min_amount REAL,
            claim_count INTEGER,
            common_merchants TEXT,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(employee_id, category)
        )
        ''')
        
        # Check if pattern exists
        cursor.execute('''
        SELECT avg_amount, max_amount, min_amount, claim_count, common_merchants
        FROM employee_patterns
        WHERE employee_id = ? AND category = ?
        ''', (employee_id, category))
        
        pattern = cursor.fetchone()
        
        if pattern:
            # Update existing pattern
            old_avg, old_max, old_min, count, merchants_json = pattern
            
            # Calculate new average
            new_count = count + 1
            new_avg = ((old_avg * count) + amount) / new_count
            new_max = max(old_max, amount)
            new_min = min(old_min, amount)
            
            # Update common merchants
            merchants = json.loads(merchants_json) if merchants_json else {}
            merchants[merchant_name] = merchants.get(merchant_name, 0) + 1
            
            cursor.execute('''
            UPDATE employee_patterns
            SET avg_amount = ?, max_amount = ?, min_amount = ?, 
                claim_count = ?, common_merchants = ?, last_updated = CURRENT_TIMESTAMP
            WHERE employee_id = ? AND category = ?
            ''', (new_avg, new_max, new_min, new_count, json.dumps(merchants), employee_id, category))
            
        else:
            # Create new pattern
            merchants = {merchant_name: 1}
            cursor.execute('''
            INSERT INTO employee_patterns 
            (employee_id, category, avg_amount, max_amount, min_amount, claim_count, common_merchants)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (employee_id, category, amount, amount, amount, 1, json.dumps(merchants)))
        
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "pattern_updated": True
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# ==================== TOOL 14: Generate Monthly Report ====================
def generate_monthly_report() -> dict:
    """
    TOOL 14: Generate comprehensive monthly expense analytics report.
    Returns statistics on claims, approvals, fraud detection, etc.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Get current month range
        now = datetime.now()
        first_day = now.replace(day=1).strftime('%Y-%m-%d')
        
        # Total claims this month
        cursor.execute('''
        SELECT COUNT(*), SUM(total_amount) FROM expense_claims
        WHERE created_at >= ?
        ''', (first_day,))
        
        total_data = cursor.fetchone()
        total_claims = total_data[0] if total_data[0] else 0
        total_amount = total_data[1] if total_data[1] else 0.0
        
        # Approved vs Rejected
        cursor.execute('''
        SELECT status, COUNT(*), SUM(total_amount) FROM expense_claims
        WHERE created_at >= ?
        GROUP BY status
        ''', (first_day,))
        
        status_breakdown = {}
        for status, count, amount in cursor.fetchall():
            status_breakdown[status] = {
                "count": count,
                "total_amount": amount or 0.0
            }
        
        # Fraud detection stats
        cursor.execute('''
        SELECT 
            COUNT(*) as total_checked,
            SUM(CASE WHEN is_duplicate = 1 THEN 1 ELSE 0 END) as duplicates,
            SUM(CASE WHEN fraud_risk_level = 'high' THEN 1 ELSE 0 END) as high_risk,
            SUM(CASE WHEN fraud_risk_level = 'medium' THEN 1 ELSE 0 END) as medium_risk
        FROM expense_claims
        WHERE created_at >= ?
        ''', (first_day,))
        
        fraud_data = cursor.fetchone()
        
        # Category breakdown
        cursor.execute('''
        SELECT category, COUNT(*), SUM(total_amount) FROM expense_claims
        WHERE created_at >= ?
        GROUP BY category
        ''', (first_day,))
        
        category_breakdown = {}
        for cat, count, amount in cursor.fetchall():
            category_breakdown[cat] = {
                "count": count,
                "total_amount": amount or 0.0
            }
        
        # Average approval time (for claims that require review)
        cursor.execute('''
        SELECT AVG(
            JULIANDAY(updated_at) - JULIANDAY(created_at)
        ) * 24 as avg_hours
        FROM expense_claims
        WHERE created_at >= ? AND status IN ('approved', 'rejected')
        ''', (first_day,))
        
        avg_hours = cursor.fetchone()[0]
        avg_approval_time = f"{avg_hours:.1f} hours" if avg_hours else "N/A"
        
        conn.close()
        
        # Build report
        report = {
            "report_period": f"{now.strftime('%B %Y')}",
            "generated_at": now.strftime('%Y-%m-%d %H:%M:%S'),
            "summary": {
                "total_claims": total_claims,
                "total_amount": f"${total_amount:.2f}",
                "avg_claim_amount": f"${total_amount/total_claims if total_claims > 0 else 0:.2f}",
                "avg_approval_time": avg_approval_time
            },
            "status_breakdown": status_breakdown,
            "fraud_detection": {
                "total_checked": fraud_data[0],
                "duplicates_found": fraud_data[1],
                "high_risk_claims": fraud_data[2],
                "medium_risk_claims": fraud_data[3],
                "fraud_prevention_rate": f"{(fraud_data[1] + fraud_data[2]) / fraud_data[0] * 100 if fraud_data[0] > 0 else 0:.1f}%"
            },
            "category_breakdown": category_breakdown
        }
        
        return {
            "success": True,
            "report": report
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }