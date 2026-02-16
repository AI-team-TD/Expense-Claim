#!/usr/bin/env python3
"""
Debug script to test OCR date extraction
"""
from datetime import datetime

# Test cases for date parsing
test_dates = [
    "22/01/2026",      # DD/MM/YYYY (common in Pakistan)
    "01/22/2026",      # MM/DD/YYYY (US format)
    "2026-01-22",      # YYYY-MM-DD (ISO format)
    "22-01-2026",      # DD-MM-YYYY
    "Jan 22, 2026",    # Text format
    "22 Jan 2026",     # Text format
]

print("Testing date formats:")
print(f"Current system date: {datetime.now()}")
print()

for date_str in test_dates:
    print(f"Input: '{date_str}'")
    
    # Try different parsers
    formats = [
        ('%d/%m/%Y', 'DD/MM/YYYY'),
        ('%m/%d/%Y', 'MM/DD/YYYY'),
        ('%Y-%m-%d', 'YYYY-MM-DD'),
        ('%d-%m-%Y', 'DD-MM-YYYY'),
        ('%b %d, %Y', 'MMM DD, YYYY'),
        ('%d %b %Y', 'DD MMM YYYY'),
    ]
    
    for fmt, name in formats:
        try:
            parsed = datetime.strptime(date_str, fmt)
            result = parsed.strftime('%Y-%m-%d')
            days_diff = (datetime.now() - parsed).days
            status = "✓ PAST" if days_diff > 0 else "✗ FUTURE" if days_diff < 0 else "= TODAY"
            print(f"  ✓ {name:15} → {result} ({days_diff:3d} days {status})")
            break
        except ValueError:
            pass
    else:
        print(f"  ✗ No format matched")
    print()

# Test the actual receipt date scenario
print("=" * 60)
print("SCENARIO: Receipt from 22 Jan 2026, System date 12 Feb 2026")
print("=" * 60)
receipt_date = datetime(2026, 1, 22)
system_date = datetime.now()
days_old = (system_date - receipt_date).days
print(f"Receipt date: {receipt_date.strftime('%Y-%m-%d')}")
print(f"System date:  {system_date.strftime('%Y-%m-%d')}")
print(f"Days old:     {days_old} days (SHOULD BE PAST, NOT FUTURE)")
print()

# Check if validation should pass
if receipt_date <= system_date:
    print("✓ Receipt is in the PAST - VALID")
else:
    print("✗ Receipt is in the FUTURE - INVALID")
