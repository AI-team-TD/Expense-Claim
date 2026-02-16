import sqlite3

def update_database_for_approval_and_compliance():
    """
    Add approval hierarchy and compliance logging tables.
    
    Based on Microsoft Agent Framework audit trail patterns:
    - Tracks approval workflow at each level
    - Maintains compliance event log
    - Enables reporting and analytics
    """
    conn = sqlite3.connect('expense_tracker.db')
    cursor = conn.cursor()
    
    print("Creating approval hierarchy and compliance tracking tables...")
    
    # ==================== TABLE 1: Approval Workflow ====================
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS approval_workflow (
        approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
        claim_id INTEGER NOT NULL,
        employee_id INTEGER NOT NULL,
        approval_level TEXT NOT NULL,
        approver_role TEXT NOT NULL,
        approver_department TEXT,
        approval_status TEXT DEFAULT 'pending',
        amount REAL NOT NULL,
        category TEXT,
        approval_priority TEXT,
        sla_hours INTEGER,
        submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        reviewed_at TIMESTAMP,
        reviewed_by TEXT,
        approval_notes TEXT,
        escalation_required BOOLEAN DEFAULT 0,
        FOREIGN KEY (claim_id) REFERENCES expense_claims(claim_id),
        FOREIGN KEY (employee_id) REFERENCES employees(employee_id)
    )
    ''')
    print("✓ Created: approval_workflow table")
    
    # ==================== TABLE 2: Compliance Logs ====================
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS compliance_logs (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_type TEXT NOT NULL,
        severity TEXT NOT NULL,
        claim_id INTEGER,
        employee_id INTEGER,
        employee_name TEXT,
        department TEXT,
        description TEXT NOT NULL,
        amount REAL DEFAULT 0.0,
        category TEXT,
        additional_data TEXT,
        logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        resolved BOOLEAN DEFAULT 0,
        resolved_at TIMESTAMP,
        resolved_by TEXT,
        FOREIGN KEY (claim_id) REFERENCES expense_claims(claim_id),
        FOREIGN KEY (employee_id) REFERENCES employees(employee_id)
    )
    ''')
    print("✓ Created: compliance_logs table")
    
    # ==================== TABLE 3: Compliance Statistics ====================
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS compliance_statistics (
        stat_id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_type TEXT UNIQUE NOT NULL,
        total_count INTEGER DEFAULT 0,
        last_occurrence TIMESTAMP,
        first_occurrence TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    print("✓ Created: compliance_statistics table")
    
    # ==================== TABLE 4: Approval History (Audit Trail) ====================
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS approval_history (
        history_id INTEGER PRIMARY KEY AUTOINCREMENT,
        approval_id INTEGER NOT NULL,
        action TEXT NOT NULL,
        performed_by TEXT NOT NULL,
        performed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        notes TEXT,
        FOREIGN KEY (approval_id) REFERENCES approval_workflow(approval_id)
    )
    ''')
    print("✓ Created: approval_history table")
    
    # ==================== ADD COLUMNS TO expense_claims ====================
    print("\nAdding approval tracking columns to expense_claims...")
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN approval_level TEXT
        ''')
        print("✓ Added: approval_level")
    except sqlite3.OperationalError:
        print("  Column 'approval_level' already exists")
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN approver_role TEXT
        ''')
        print("✓ Added: approver_role")
    except sqlite3.OperationalError:
        print("  Column 'approver_role' already exists")
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN requires_escalation BOOLEAN DEFAULT 0
        ''')
        print("✓ Added: requires_escalation")
    except sqlite3.OperationalError:
        print("  Column 'requires_escalation' already exists")
    
    try:
        cursor.execute('''
        ALTER TABLE expense_claims 
        ADD COLUMN compliance_logged BOOLEAN DEFAULT 0
        ''')
        print("✓ Added: compliance_logged")
    except sqlite3.OperationalError:
        print("  Column 'compliance_logged' already exists")
    
    # ==================== CREATE INDEXES FOR PERFORMANCE ====================
    print("\nCreating indexes for performance...")
    
    cursor.execute('''
    CREATE INDEX IF NOT EXISTS idx_approval_claim_id 
    ON approval_workflow(claim_id)
    ''')
    
    cursor.execute('''
    CREATE INDEX IF NOT EXISTS idx_approval_status 
    ON approval_workflow(approval_status)
    ''')
    
    cursor.execute('''
    CREATE INDEX IF NOT EXISTS idx_compliance_employee 
    ON compliance_logs(employee_id, logged_at DESC)
    ''')
    
    cursor.execute('''
    CREATE INDEX IF NOT EXISTS idx_compliance_type 
    ON compliance_logs(event_type, severity)
    ''')
    
    print("✓ Created performance indexes")
    
    conn.commit()
    conn.close()
    
    print("\n" + "="*60)
    print("✅ DATABASE SUCCESSFULLY UPDATED!")
    print("="*60)
    print("\nNew Tables Created:")
    print("  1. approval_workflow - Tracks approval routing")
    print("  2. compliance_logs - Logs all compliance events")
    print("  3. compliance_statistics - Aggregated compliance metrics")
    print("  4. approval_history - Audit trail for approvals")
    print("\nNew Columns Added to expense_claims:")
    print("  - approval_level")
    print("  - approver_role")
    print("  - requires_escalation")
    print("  - compliance_logged")
    print("\n" + "="*60)

if __name__ == "__main__":
    update_database_for_approval_and_compliance()