import sqlite3

def update_database_for_fraud_detection():
    """Add fraud detection columns to expense_claims table"""
    conn = sqlite3.connect('expense_tracker.db')
    cursor = conn.cursor()
    
    # Add new columns for fraud detection
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN receipt_hash TEXT
        ''')
    except:
        pass  # Column already exists
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN is_duplicate BOOLEAN DEFAULT 0
        ''')
    except:
        pass
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN fraud_risk_level TEXT
        ''')
    except:
        pass
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN fraud_score INTEGER
        ''')
    except:
        pass
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN requires_manual_review BOOLEAN DEFAULT 0
        ''')
    except:
        pass
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN anomalies_detected TEXT
        ''')
    except:
        pass
    
    conn.commit()
    conn.close()
    print("✅ Database updated for fraud detection!")

if __name__ == "__main__":
    update_database_for_fraud_detection()