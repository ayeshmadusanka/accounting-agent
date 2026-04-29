import sqlite3
from datetime import datetime
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
import json

@dataclass
class JournalEntry:
    """Represents a single journal entry line."""
    date: str
    account_code: str
    account_name: str
    debit: float
    credit: float
    description: str
    reference: str
    entry_id: str

class Ledger:
    """Manages the accounting ledger using SQLite."""

    def __init__(self, db_path: str = "ledger.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self._create_tables()

    def _create_tables(self):
        """Create database tables."""
        cursor = self.conn.cursor()

        # Journal entries table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS journal_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_id TEXT NOT NULL,
                date TEXT NOT NULL,
                account_code TEXT NOT NULL,
                account_name TEXT NOT NULL,
                debit REAL DEFAULT 0,
                credit REAL DEFAULT 0,
                description TEXT,
                reference TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(entry_id, account_code)
            )
        """)

        # Account balances table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS account_balances (
                account_code TEXT PRIMARY KEY,
                account_name TEXT NOT NULL,
                debit_total REAL DEFAULT 0,
                credit_total REAL DEFAULT 0,
                balance REAL DEFAULT 0,
                normal_balance TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Transaction log
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transaction_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_id TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        self.conn.commit()

    def post_entry(self, entry: JournalEntry) -> bool:
        """Post a single journal entry line."""
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO journal_entries
                (entry_id, date, account_code, account_name, debit, credit, description, reference)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (entry.entry_id, entry.date, entry.account_code, entry.account_name,
                  entry.debit, entry.credit, entry.description, entry.reference))

            self._update_balance(entry.account_code, entry.account_name, entry.debit, entry.credit)
            self._log_transaction(entry.entry_id, "POST", asdict(entry))
            self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            raise Exception(f"Failed to post entry: {str(e)}")

    def post_batch(self, entries: List[JournalEntry]) -> Dict[str, any]:
        """Post multiple journal entries as a batch."""
        result = {"success": [], "failed": [], "errors": [], "balanced": False}

        try:
            # Start transaction
            cursor = self.conn.cursor()

            # Calculate totals first for validation
            total_debit = sum(e.debit for e in entries)
            total_credit = sum(e.credit for e in entries)

            if abs(total_debit - total_credit) > 0.01:
                result["errors"].append(f"Debits ({total_debit}) != Credits ({total_credit})")
                return result

            result["balanced"] = True

            # Post each entry
            for entry in entries:
                try:
                    cursor.execute("""
                        INSERT OR REPLACE INTO journal_entries
                        (entry_id, date, account_code, account_name, debit, credit, description, reference)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (entry.entry_id, entry.date, entry.account_code, entry.account_name,
                          entry.debit, entry.credit, entry.description, entry.reference))

                    self._update_balance_in_txn(cursor, entry.account_code, entry.account_name, entry.debit, entry.credit)
                    result["success"].append(entry.entry_id)
                except Exception as e:
                    result["errors"].append(f"Failed to post {entry.entry_id}: {str(e)}")

            if result["errors"]:
                self.conn.rollback()
            else:
                self.conn.commit()

        except Exception as e:
            self.conn.rollback()
            result["errors"].append(str(e))

        return result

    def _update_balance(self, account_code: str, account_name: str, debit: float, credit: float):
        """Update account balance."""
        cursor = self.conn.cursor()
        self._update_balance_in_txn(cursor, account_code, account_name, debit, credit)

    def _update_balance_in_txn(self, cursor, account_code: str, account_name: str, debit: float, credit: float):
        """Update account balance within a transaction."""
        # Determine normal balance based on account code range
        normal_balance = self._get_normal_balance(account_code)

        initial_balance = self._calculate_balance(debit, credit, normal_balance)
        balance_change = self._calculate_balance_change(debit, credit, normal_balance)

        cursor.execute("""
            INSERT INTO account_balances (account_code, account_name, debit_total, credit_total, balance, normal_balance)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(account_code) DO UPDATE SET
                debit_total = debit_total + excluded.debit_total,
                credit_total = credit_total + excluded.credit_total,
                balance = balance + ?,
                updated_at = CURRENT_TIMESTAMP
        """, (account_code, account_name, debit, credit, initial_balance, normal_balance, balance_change))

    def _get_normal_balance(self, account_code: str) -> str:
        """Determine normal balance (DR/CR) from account code."""
        code = int(account_code.split('-')[0]) if '-' in account_code else int(account_code)

        if 1000 <= code < 2000:  # Assets
            return "DR"
        elif 2000 <= code < 3000:  # Liabilities
            return "CR"
        elif 3000 <= code < 4000:  # Equity
            return "CR"
        elif 4000 <= code < 5000:  # Revenue
            return "CR"
        elif 5000 <= code < 9000:  # Expenses
            return "DR"
        return "DR"  # Default

    def _calculate_balance(self, debit: float, credit: float, normal_balance: str) -> float:
        """Calculate net balance based on normal balance."""
        if normal_balance == "DR":
            return debit - credit
        return credit - debit

    def _calculate_balance_change(self, debit: float, credit: float, normal_balance: str) -> float:
        """Calculate balance change for update."""
        if normal_balance == "DR":
            return debit - credit
        return credit - debit

    def get_account_balance(self, account_code: str) -> Optional[Dict]:
        """Get current balance for an account."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT account_code, account_name, debit_total, credit_total, balance, normal_balance
            FROM account_balances WHERE account_code = ?
        """, (account_code,))
        row = cursor.fetchone()
        if row:
            return {
                "account_code": row[0],
                "account_name": row[1],
                "debit_total": row[2],
                "credit_total": row[3],
                "balance": row[4],
                "normal_balance": row[5]
            }
        return None

    def get_trial_balance(self) -> List[Dict]:
        """Get trial balance for all accounts."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT account_code, account_name, debit_total, credit_total, balance, normal_balance
            FROM account_balances
            ORDER BY account_code
        """)
        return [self._row_to_dict(cursor, row) for row in cursor.fetchall()]

    def get_entries_by_date(self, date: str) -> List[Dict]:
        """Get all journal entries for a specific date."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT entry_id, date, account_code, account_name, debit, credit, description, reference
            FROM journal_entries WHERE date = ?
            ORDER BY entry_id, account_code
        """, (date,))
        return [self._row_to_dict(cursor, row) for row in cursor.fetchall()]

    def get_entries_by_account(self, account_code: str) -> List[Dict]:
        """Get all journal entries for an account."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT entry_id, date, account_code, account_name, debit, credit, description, reference
            FROM journal_entries WHERE account_code = ?
            ORDER BY date DESC
        """, (account_code,))
        return [self._row_to_dict(cursor, row) for row in cursor.fetchall()]

    def _row_to_dict(self, cursor, row) -> Dict:
        """Convert cursor row to dictionary."""
        columns = [desc[0] for desc in cursor.description]
        return dict(zip(columns, row))

    def _log_transaction(self, entry_id: str, action: str, details: Dict):
        """Log transaction action."""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO transaction_log (entry_id, action, details)
            VALUES (?, ?, ?)
        """, (entry_id, action, json.dumps(details)))

    def get_transaction_log(self, limit: int = 100) -> List[Dict]:
        """Get recent transaction log entries."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT entry_id, action, details, timestamp
            FROM transaction_log
            ORDER BY timestamp DESC
            LIMIT ?
        """, (limit,))
        return [self._row_to_dict(cursor, row) for row in cursor.fetchall()]

    def close(self):
        """Close database connection."""
        self.conn.close()
