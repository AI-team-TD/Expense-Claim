import sqlite3

def create_database():
    """Create expense tracking database"""
    conn = sqlite3.connect('expense_tracker.db')
    cursor = conn.cursor()
    
    # Employees table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS employees (
        employee_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        department TEXT,
        meal_budget REAL DEFAULT 15000.00,
        travel_budget REAL DEFAULT 5000.00,
        office_supplies_budget REAL DEFAULT 2000.00,
        parking_budget REAL DEFAULT 300.00,
        medical_budget REAL DEFAULT 100000.00,
        other_budget REAL DEFAULT 100000.00
    )
    ''')
    
    # Expense Claims table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS expense_claims (
        claim_id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER,
        merchant_name TEXT,
        transaction_date TEXT,
        total_amount REAL,
        category TEXT,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (employee_id) REFERENCES employees(employee_id)
    )
    ''')
    
    # Policy Rules table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS policy_rules (
        rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
        category TEXT,
        per_item_limit REAL,
        receipt_required_above REAL
    )
    ''')
    
 # Insert sample employees
    cursor.execute('''
    INSERT OR IGNORE INTO employees 
    (employee_id, name, department, meal_budget, travel_budget, office_supplies_budget, parking_budget, medical_budget, other_budget)
    VALUES 
    (1, 'John Doe', 'Engineering', 15000.00, 5000.00, 2000.00, 300.00, 100000.00, 100.00),
    (2, 'Alice Smith', 'HR', 15000.00, 5000.00, 2000.00, 300.00, 1200005.75, 100000.00),
    (3, 'Bob Johnson', 'Finance', 1575.75, 5252.52, 2181.81, 327.27, 136360.36, 100.00),
    (4, 'Sara Khan', 'Marketing', 14747.47, 4915.98, 1966.18, 2949.49, 123456789.00, 100.00),
    (5, 'Ahmed Ali', 'Operations', 168421.84, 56148.39, 224593.49, 336842.11, 147894736.00, 100.00),
    (6, 'Emily Brown', 'Engineering', 178947368.00, 59649122.00, 23859649.00, 35789473.00, 123456789.00, 100.00),
    (7, 'Michael Davis', 'Sales', 430.00, 1700.00, 270.00, 160.00, 88.00, 100.00),
    (8, 'Linda Wilson', 'Support', 410.00, 1550.00, 255.00, 155.00, 82.00, 100.00),
    (9, 'David Lee', 'Finance', 460.00, 1850.00, 275.00, 185.00, 88.00, 100.00),
    (10, 'Nora White', 'HR', 410.00, 1550.00, 255.00, 160.00, 82.00, 100.00),
    (11, 'Mohammed Yusuf', 'Marketing', 430.00, 1650.00, 265.00, 175.00, 87.00, 100.00),
    (12, 'Fatima Zahra', 'Operations', 10000.00, 15000.00, 5000.00, 2000.00, 90000.00, 100000.00)               
    ''')

    
    # Insert policy rules
    cursor.execute('''
    INSERT OR IGNORE INTO policy_rules (rule_id, category, per_item_limit, receipt_required_above)
    VALUES 
    (1, 'meal', 15000.00, 25.00),
    (2, 'travel', 5000.00, 100.00),
    (3, 'office_supplies', 2000.00, 50.00),
    (4, 'parking', 3000.00, 10.00),
    (5, 'medical', 10000.00, 75.00),               
    (6, 'other', 10000.00, 25.00)
    ''')
    
    conn.commit()
    conn.close()
    print("✅ Database created successfully!")

if __name__ == "__main__":
    create_database()