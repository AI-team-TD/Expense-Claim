import sqlite3

def update_database_for_date_validation():
    """
    Add date validation columns to expense_claims table.
    
    Based on Microsoft Agent Framework best practices:
    - Store validation results for audit trail
    - Track validation type for analytics
    - Record days since transaction for reporting
    """
    conn = sqlite3.connect('expense_tracker.db')
    cursor = conn.cursor()
    
    # Add new columns for date validation
    print("Adding date validation columns...")
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN date_validation_passed BOOLEAN DEFAULT 1
        ''')
        print("✓ Added: date_validation_passed")
    except sqlite3.OperationalError:
        print("  Column 'date_validation_passed' already exists")
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN date_validation_reason TEXT
        ''')
        print("✓ Added: date_validation_reason")
    except sqlite3.OperationalError:
        print("  Column 'date_validation_reason' already exists")
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN days_since_transaction INTEGER
        ''')
        print("✓ Added: days_since_transaction")
    except sqlite3.OperationalError:
        print("  Column 'days_since_transaction' already exists")
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN date_validation_type TEXT
        ''')
        print("✓ Added: date_validation_type")
    except sqlite3.OperationalError:
        print("  Column 'date_validation_type' already exists")
    
    conn.commit()
    conn.close()
    print("\n✅ Database updated for date validation successfully!")
    print("\nNew fields added:")
    print("  - date_validation_passed: Boolean flag")
    print("  - date_validation_reason: Human-readable explanation")
    print("  - days_since_transaction: Age of receipt in days")
    print("  - date_validation_type: Validation result type (success/future_date/expired_claim_period/format_error)")

if __name__ == "__main__":
    update_database_for_date_validation()