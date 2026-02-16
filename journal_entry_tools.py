from typing import Annotated
from pydantic import Field
import sqlite3
from datetime import datetime

# ==================== TOOL 25: Create Journal Entry ====================
def create_journal_entry(
    claim_id: Annotated[int, Field(description="Expense claim ID")],
    employee_id: Annotated[int, Field(description="Employee ID")],
    amount: Annotated[float, Field(description="Reimbursement amount")],
    category: Annotated[str, Field(description="Expense category")],
    merchant_name: Annotated[str, Field(description="Merchant name")],
    transaction_date: Annotated[str, Field(description="Transaction date YYYY-MM-DD")]
) -> dict:
    """
    TOOL 25: Create accounting journal entry for expense reimbursement.
    
    Based on Microsoft Dynamics 365 Finance journal entry pattern:
    - Creates double-entry bookkeeping records
    - Debit: Expense Account (increases expense)
    - Credit: Accounts Payable (liability to employee)
    
    This follows Microsoft Agent Framework pattern for ERP journal entries
    as documented in Dynamics 365 Finance agents.
    
    Returns journal entry details and voucher number.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Create journal_entries table if not exists
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS journal_entries (
            journal_id INTEGER PRIMARY KEY AUTOINCREMENT,
            claim_id INTEGER NOT NULL,
            employee_id INTEGER NOT NULL,
            voucher_number TEXT NOT NULL,
            entry_date TEXT NOT NULL,
            description TEXT,
            debit_account TEXT NOT NULL,
            credit_account TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT DEFAULT 'pending',
            posted_date TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (claim_id) REFERENCES expense_claims(claim_id),
            FOREIGN KEY (employee_id) REFERENCES employees(employee_id)
        )
        ''')
        
        # Create journal_lines table for detailed entries
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS journal_lines (
            line_id INTEGER PRIMARY KEY AUTOINCREMENT,
            journal_id INTEGER NOT NULL,
            line_number INTEGER NOT NULL,
            account_type TEXT NOT NULL,
            account_number TEXT NOT NULL,
            debit_amount REAL DEFAULT 0.0,
            credit_amount REAL DEFAULT 0.0,
            description TEXT,
            FOREIGN KEY (journal_id) REFERENCES journal_entries(journal_id)
        )
        ''')
        
        # Generate voucher number
        today = datetime.now()
        voucher_number = f"JE-{today.strftime('%Y%m%d')}-{claim_id}"
        
        # Get employee info
        cursor.execute('SELECT name, department FROM employees WHERE employee_id = ?', (employee_id,))
        emp_data = cursor.fetchone()
        employee_name = emp_data[0] if emp_data else f"Employee #{employee_id}"
        department = emp_data[1] if emp_data else "Unknown"
        
        # Map category to GL accounts (Chart of Accounts)
        account_mapping = {
            "meal": {"expense": "6100", "description": "Meals and Entertainment"},
            "travel": {"expense": "6200", "description": "Travel Expense"},
            "office_supplies": {"expense": "6300", "description": "Office Supplies"},
            "parking": {"expense": "6400", "description": "Parking Expense"},
            "medical": {"expense": "6500", "description": "Medical Expense"},
            "other": {"expense": "6900", "description": "Other Expense"}
        }
        
        expense_account = account_mapping.get(category, account_mapping["other"])
        
        # Create journal entry header
        description = f"Employee Reimbursement - {employee_name} - {merchant_name}"
        
        cursor.execute('''
        INSERT INTO journal_entries
        (claim_id, employee_id, voucher_number, entry_date, description, 
         debit_account, credit_account, amount, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (claim_id, employee_id, voucher_number, transaction_date, description,
              expense_account["expense"], "2100", amount, "pending"))
        
        journal_id = cursor.lastrowid
        
        # Create journal lines (double-entry)
        # Line 1: Debit Expense Account
        cursor.execute('''
        INSERT INTO journal_lines
        (journal_id, line_number, account_type, account_number, debit_amount, description)
        VALUES (?, ?, ?, ?, ?, ?)
        ''', (journal_id, 1, "Expense", expense_account["expense"], amount, 
              f"{expense_account['description']} - {merchant_name}"))
        
        # Line 2: Credit Accounts Payable (Employee Reimbursements)
        cursor.execute('''
        INSERT INTO journal_lines
        (journal_id, line_number, account_type, account_number, credit_amount, description)
        VALUES (?, ?, ?, ?, ?, ?)
        ''', (journal_id, 2, "Liability", "2100", amount, 
              f"Payable to {employee_name}"))
        
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "journal_entry_created": True,
            "journal_id": journal_id,
            "voucher_number": voucher_number,
            "entry_date": transaction_date,
            "amount": amount,
            "debit_account": expense_account["expense"],
            "debit_description": expense_account["description"],
            "credit_account": "2100",
            "credit_description": "Accounts Payable - Employee Reimbursements",
            "status": "pending",
            "message": f"Journal entry {voucher_number} created. Debit: {expense_account['expense']}, Credit: 2100, Amount: ${amount:.2f}"
        }
        
    except Exception as e:
        return {
            "success": False,
            "journal_entry_created": False,
            "error": str(e)
        }


# ==================== TOOL 26: Post Journal Entry ====================
def post_journal_entry(
    journal_id: Annotated[int, Field(description="Journal entry ID to post")]
) -> dict:
    """
    TOOL 26: Post (finalize) a journal entry to the general ledger.
    
    Based on Microsoft Dynamics 365 Finance posting pattern:
    - Changes status from 'pending' to 'posted'
    - Records posting timestamp
    - In real ERP: would update GL balances
    
    Returns posting confirmation.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Update journal entry status
        cursor.execute('''
        UPDATE journal_entries
        SET status = 'posted', posted_date = ?
        WHERE journal_id = ?
        ''', (datetime.now().strftime('%Y-%m-%d'), journal_id))
        
        if cursor.rowcount == 0:
            return {
                "success": False,
                "error": f"Journal entry {journal_id} not found"
            }
        
        # Get journal details
        cursor.execute('''
        SELECT voucher_number, amount, debit_account, credit_account
        FROM journal_entries
        WHERE journal_id = ?
        ''', (journal_id,))
        
        journal_data = cursor.fetchone()
        
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "journal_posted": True,
            "journal_id": journal_id,
            "voucher_number": journal_data[0],
            "amount": journal_data[1],
            "posted_date": datetime.now().strftime('%Y-%m-%d'),
            "message": f"Journal entry {journal_data[0]} posted successfully"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# ==================== TOOL 27: Get Journal Entry Details ====================
def get_journal_entry(
    claim_id: Annotated[int, Field(description="Expense claim ID")]
) -> dict:
    """
    TOOL 27: Retrieve journal entry details for an expense claim.
    
    Returns complete journal entry with all lines.
    """
    try:
        conn = sqlite3.connect('expense_tracker.db')
        cursor = conn.cursor()
        
        # Get journal header
        cursor.execute('''
        SELECT journal_id, voucher_number, entry_date, description,
               debit_account, credit_account, amount, status, posted_date
        FROM journal_entries
        WHERE claim_id = ?
        ''', (claim_id,))
        
        journal_data = cursor.fetchone()
        
        if not journal_data:
            return {
                "success": False,
                "message": "No journal entry found for this claim"
            }
        
        journal_id = journal_data[0]
        
        # Get journal lines
        cursor.execute('''
        SELECT line_number, account_type, account_number, 
               debit_amount, credit_amount, description
        FROM journal_lines
        WHERE journal_id = ?
        ORDER BY line_number
        ''', (journal_id,))
        
        lines = cursor.fetchall()
        
        conn.close()
        
        return {
            "success": True,
            "journal_id": journal_id,
            "voucher_number": journal_data[1],
            "entry_date": journal_data[2],
            "description": journal_data[3],
            "amount": journal_data[6],
            "status": journal_data[7],
            "posted_date": journal_data[8],
            "lines": [
                {
                    "line_number": line[0],
                    "account_type": line[1],
                    "account_number": line[2],
                    "debit": line[3],
                    "credit": line[4],
                    "description": line[5]
                }
                for line in lines
            ]
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }