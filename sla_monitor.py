#!/usr/bin/env python3
"""
SLA Background Monitor
Runs periodically to check for SLA breaches and send alerts.
Based on Microsoft Agent Framework background job patterns.

Usage:
  python sla_monitor.py           # Run once
  
For production: Schedule with cron (Linux) or Task Scheduler (Windows)
  */30 * * * * python /path/to/sla_monitor.py  # Every 30 minutes
"""

import sys
from datetime import datetime
from sla_tracking_tools import monitor_all_slas, send_sla_alert, check_sla_status

def run_sla_check():
    """Main monitoring function"""
    print(f"\n{'='*60}")
    print(f"SLA Monitor Running: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}\n")
    
    # Check all pending approvals
    result = monitor_all_slas()
    
    if not result['success']:
        print(f"ERROR: {result.get('error')}")
        return
    
    print(f"Total Pending: {result['total_pending']}")
    print(f"Breached: {result['breached_count']}")
    print(f"At Risk: {result['at_risk_count']}")
    print(f"Within SLA: {result['within_sla_count']}\n")
    
    # Send alerts for breached SLAs
    if result['breached_count'] > 0:
        print("⚠️  SLA BREACHES DETECTED:")
        for item in result['breached']:
            print(f"  - Approval #{item['approval_id']} (Claim #{item['claim_id']})")
            print(f"    Level: {item['approval_level']}")
            print(f"    Overdue by: {abs(item['remaining_hours']):.1f} hours\n")
            
            # Send alert
            send_sla_alert(
                approval_id=item['approval_id'],
                alert_type='breach',
                recipient=item['approval_level']
            )
    
    # Warn about at-risk approvals
    if result['at_risk_count'] > 0:
        print("⏰ AT-RISK APPROVALS (< 6 hours remaining):")
        for item in result['at_risk']:
            print(f"  - Approval #{item['approval_id']} (Claim #{item['claim_id']})")
            print(f"    Level: {item['approval_level']}")
            print(f"    Time remaining: {item['remaining_hours']:.1f} hours\n")
            
            # Send warning
            send_sla_alert(
                approval_id=item['approval_id'],
                alert_type='warning',
                recipient=item['approval_level']
            )
    
    if result['breached_count'] == 0 and result['at_risk_count'] == 0:
        print("✅ All approvals within SLA\n")
    
    print(f"{'='*60}\n")

if __name__ == "__main__":
    run_sla_check()