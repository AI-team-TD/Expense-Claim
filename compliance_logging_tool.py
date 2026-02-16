from typing import Annotated
from pydantic import Field
import sqlite3
from datetime import datetime
import json

# ==================== TOOL 17: Log Compliance Event ====================
def log_compliance_event(
    event_type: Annotated[str, Field(description="Type of compliance event: policy_violation, fraud_detected, approval_required, date_expired, duplicate_receipt, budget_exceeded, etc.")],
    severity: Annotated[str, Field(description="Severity level: low, medium, high, critical")],
    claim_id: Annotated[int, Field(description="Expense claim ID")],
    employee_id: Annotated[int, Field(description="Employee ID")],
    description: Annotated[str, Field(description="Detailed description of compliance event")],
    amount: Annotated[float, Field(description="Claim amount")] = 0.0,
    category: Annotated[str, Field(description="Expense category")] = "unknown",
    additional_data: Annotated[str, Field(description="Additional JSON data about the event")] = "{}"
) -> dict:
    """
    TOOL 17: Log compliance events for audit trail and risk management.
    
    Based on Microsoft Agent Framework audit patterns:
    - Captures all compliance-related events
    - Provides audit trail for regulatory compliance
    - Enables trend analysis and risk detection
    - Supports integration with Microsoft Purview for advanced compliance
    
    Event Types:
    - policy_violation: Policy rule broken
    - fraud_detected: Fraudulent activity suspected
    - approval_required: Escalation needed
    - date_expired: Receipt outside claim period
    - duplicate_receipt: Duplicate submission detected
    - budget_exceeded: Budget limit exceeded
    - unusual_pattern: Anomalous spending behavior
    - system_error: Technical issues during processing
    
    Severity Levels:
    - low: Minor issues, informational
    - medium: Requires attention, not urgent
    - high: Significant issue, needs prompt review
    - critical: Severe violation, immediate action required
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Parse additional data
        try:
            additional_info = json.loads(additional_data) if additional_data else {}
        except json.JSONDecodeError:
            additional_info = {"raw_data": additional_data}
        
        # Get employee info for context
        cursor.execute('''
        SELECT name, department FROM employees WHERE employee_id = ?
        ''', (employee_id,))
        
        emp_data = cursor.fetchone()
        employee_name = emp_data[0] if emp_data else f"Employee #{employee_id}"
        department = emp_data[1] if emp_data else "Unknown"
        
        # Insert compliance log entry
        cursor.execute('''
        INSERT INTO compliance_logs
        (event_type, severity, claim_id, employee_id, employee_name, department,
         description, amount, category, additional_data, logged_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (event_type, severity, claim_id, employee_id, employee_name, department,
              description, amount, category, json.dumps(additional_info), datetime.now()))
        
        log_id = cursor.lastrowid
        
        # Update compliance statistics
        cursor.execute('''
        INSERT OR REPLACE INTO compliance_statistics
        (event_type, total_count, last_occurrence)
        VALUES (?, 
                COALESCE((SELECT total_count FROM compliance_statistics WHERE event_type = ?), 0) + 1,
                ?)
        ''', (event_type, event_type, datetime.now()))
        
        conn.commit()
        conn.close()
        
        # Determine if notification is needed
        requires_notification = severity in ["high", "critical"]
        
        return {
            "success": True,
            "log_id": log_id,
            "event_type": event_type,
            "severity": severity,
            "claim_id": claim_id,
            "requires_notification": requires_notification,
            "message": f"Compliance event logged: {event_type} ({severity})"
        }
        
    except Exception as e:
        # Fallback: even if database fails, log to console for audit
        print(f"[COMPLIANCE LOG ERROR] {event_type} - {description} - {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "fallback_logged": True
        }


# ==================== TOOL 17B: Query Compliance History ====================
def query_compliance_history(
    employee_id: Annotated[int, Field(description="Employee ID to query")] = None,
    event_type: Annotated[str, Field(description="Filter by event type")] = None,
    severity: Annotated[str, Field(description="Filter by severity")] = None,
    days: Annotated[int, Field(description="Number of days to look back")] = 30
) -> dict:
    """
    TOOL 17B (Optional): Query compliance event history for analysis.
    
    Useful for:
    - Investigating employee compliance patterns
    - Generating compliance reports
    - Identifying systemic issues
    - Risk assessment
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Build query dynamically based on filters
        query = '''
        SELECT event_type, severity, claim_id, employee_id, employee_name, 
               description, amount, logged_at
        FROM compliance_logs
        WHERE logged_at >= datetime('now', ?)
        '''
        params = [f'-{days} days']
        
        if employee_id:
            query += ' AND employee_id = ?'
            params.append(employee_id)
        
        if event_type:
            query += ' AND event_type = ?'
            params.append(event_type)
        
        if severity:
            query += ' AND severity = ?'
            params.append(severity)
        
        query += ' ORDER BY logged_at DESC LIMIT 100'
        
        cursor.execute(query, params)
        results = cursor.fetchall()
        
        # Format results
        events = []
        for row in results:
            events.append({
                "event_type": row[0],
                "severity": row[1],
                "claim_id": row[2],
                "employee_id": row[3],
                "employee_name": row[4],
                "description": row[5],
                "amount": row[6],
                "logged_at": row[7]
            })
        
        conn.close()
        
        return {
            "success": True,
            "total_events": len(events),
            "events": events,
            "query_period_days": days
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# ==================== TOOL 17C: Generate Compliance Report ====================
def generate_compliance_report(
    days: Annotated[int, Field(description="Report period in days")] = 30
) -> dict:
    """
    TOOL 17C (Optional): Generate summary compliance report.
    
    Provides statistics on:
    - Total compliance events by type
    - Severity distribution
    - Top violators
    - Trend analysis
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        lookback_date = f'-{days} days'
        
        # Get event type breakdown
        cursor.execute('''
        SELECT event_type, COUNT(*) as count
        FROM compliance_logs
        WHERE logged_at >= datetime('now', ?)
        GROUP BY event_type
        ORDER BY count DESC
        ''', (lookback_date,))
        
        event_breakdown = {row[0]: row[1] for row in cursor.fetchall()}
        
        # Get severity breakdown
        cursor.execute('''
        SELECT severity, COUNT(*) as count
        FROM compliance_logs
        WHERE logged_at >= datetime('now', ?)
        GROUP BY severity
        ''', (lookback_date,))
        
        severity_breakdown = {row[0]: row[1] for row in cursor.fetchall()}
        
        # Get top employees with compliance issues
        cursor.execute('''
        SELECT employee_id, employee_name, COUNT(*) as violation_count
        FROM compliance_logs
        WHERE logged_at >= datetime('now', ?)
        GROUP BY employee_id
        ORDER BY violation_count DESC
        LIMIT 10
        ''', (lookback_date,))
        
        top_violators = [
            {"employee_id": row[0], "name": row[1], "violations": row[2]}
            for row in cursor.fetchall()
        ]
        
        # Total events
        cursor.execute('''
        SELECT COUNT(*) FROM compliance_logs
        WHERE logged_at >= datetime('now', ?)
        ''', (lookback_date,))
        
        total_events = cursor.fetchone()[0]
        
        conn.close()
        
        return {
            "success": True,
            "report_period_days": days,
            "total_events": total_events,
            "event_breakdown": event_breakdown,
            "severity_breakdown": severity_breakdown,
            "top_violators": top_violators,
            "generated_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
    



if __name__ == "__main__":
    # --- 1️⃣ Log some compliance events ---
    events_to_log = [
        {
            "event_type": "policy_violation",
            "severity": "medium",
            "claim_id": 101,
            "employee_id": 1,
            "description": "Receipt submitted outside claim period",
            "amount": 250,
            "category": "meal"
        },
        {
            "event_type": "fraud_detected",
            "severity": "high",
            "claim_id": 102,
            "employee_id": 1,
            "description": "Duplicate receipt detected",
            "amount": 500,
            "category": "travel"
        }
    ]

    for e in events_to_log:
        result = log_compliance_event(
            event_type=e["event_type"],
            severity=e["severity"],
            claim_id=e["claim_id"],
            employee_id=e["employee_id"],
            description=e["description"],
            amount=e["amount"],
            category=e["category"],
            additional_data=json.dumps({"note": "test event"})
        )
        print("Logged Event:", result)

    # --- 2️⃣ Query recent compliance history ---
    history = query_compliance_history(employee_id=1, days=7)
    print("\nRecent Compliance Events (last 7 days):")
    print(history)

    # --- 3️⃣ Generate a summary compliance report ---
    report = generate_compliance_report(days=7)
    print("\nCompliance Report (last 7 days):")
    print(report)
