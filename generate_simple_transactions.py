#!/usr/bin/env python3
"""Generate random transactions using simplified chart of accounts."""

import sys
import os
import random
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'my_agent'))

from my_agent.ledger import Ledger, JournalEntry
from my_agent.chart_of_accounts import ChartOfAccounts


class SimpleTransactionGenerator:
    """Generate transactions using simplified chart of accounts."""

    def __init__(self):
        self.ledger = Ledger()
        self.coa = ChartOfAccounts()

        # Transaction templates using simplified accounts
        self.transaction_types = [
            # Cash sales (20%)
            {'type': 'cash_sale', 'debit': '1100', 'credit': '4000', 'weight': 20},

            # Credit sales (15%)
            {'type': 'credit_sale', 'debit': '1200', 'credit': '4000', 'weight': 15},

            # Cash purchases (10%)
            {'type': 'cash_purchase', 'debit': '5000', 'credit': '1100', 'weight': 10},

            # Credit purchases (8%)
            {'type': 'credit_purchase', 'debit': '5000', 'credit': '2000', 'weight': 8},

            # Payments to suppliers (12%)
            {'type': 'payment_supplier', 'debit': '2000', 'credit': '1100', 'weight': 12},

            # Payments from customers (12%)
            {'type': 'payment_customer', 'debit': '1100', 'credit': '1200', 'weight': 12},

            # Operating expenses (15%)
            {'type': 'expense', 'debit': '6000', 'credit': '1100', 'weight': 15},

            # Loan received (2%)
            {'type': 'loan_received', 'debit': '1100', 'credit': '2200', 'weight': 2},

            # Loan repayment (2%)
            {'type': 'loan_repayment', 'debit': '2200', 'credit': '1100', 'weight': 2},

            # Owner investment (2%)
            {'type': 'owner_investment', 'debit': '1100', 'credit': '3000', 'weight': 2},

            # Owner withdrawal (2%)
            {'type': 'owner_withdrawal', 'debit': '3000', 'credit': '1100', 'weight': 2},
        ]

        # Build weighted list
        self.weighted_transactions = []
        for t in self.transaction_types:
            self.weighted_transactions.extend([t] * t['weight'])

        # Transaction descriptions
        self.descriptions = {
            'cash_sale': ['Cash sale', 'Retail sale', 'Over-the-counter sale', 'Walk-in sale'],
            'credit_sale': ['Credit sale to customer', 'Invoice sale', 'Terms sale to client'],
            'cash_purchase': ['Inventory purchase (cash)', 'Stock purchase', 'Materials bought'],
            'credit_purchase': ['Inventory on credit', 'Purchase from supplier', 'Stock on account'],
            'payment_supplier': ['Payment to supplier', 'Supplier payment', 'Paid vendor'],
            'payment_customer': ['Payment received from customer', 'Customer payment', 'Collection'],
            'expense': ['Operating expense payment', 'Monthly expense', 'Business expense'],
            'loan_received': ['Loan from bank', 'Business loan received', 'Bank financing'],
            'loan_repayment': ['Loan repayment', 'Paid loan installment', 'Bank loan payment'],
            'owner_investment': ['Owner investment', 'Capital contribution', 'Owner contribution'],
            'owner_withdrawal': ['Owner withdrawal', 'Owner draw', 'Personal withdrawal'],
        }

        self.customers = ['ABC Corp', 'XYZ Ltd', 'Tech Solutions', 'Global Services', 'Prime Contractors']
        self.suppliers = ['Supply Co', 'Materials Inc', 'Services Group', 'Vendor Partners']

    def get_random_date(self, start_date, end_date):
        """Get random date within range."""
        days_between = (end_date - start_date).days
        random_days = random.randint(0, days_between)
        return start_date + timedelta(days=random_days)

    def generate_amount(self, transaction_type):
        """Generate realistic transaction amount."""
        ranges = {
            'cash_sale': (100, 5000),
            'credit_sale': (500, 15000),
            'cash_purchase': (200, 5000),
            'credit_purchase': (500, 10000),
            'payment_supplier': (1000, 8000),
            'payment_customer': (500, 10000),
            'expense': (200, 3000),
            'loan_received': (5000, 25000),
            'loan_repayment': (1000, 5000),
            'owner_investment': (2000, 10000),
            'owner_withdrawal': (500, 3000),
        }

        min_amt, max_amt = ranges.get(transaction_type, (100, 1000))
        return round(random.uniform(min_amt, max_amt), 2)

    def generate_description(self, transaction_type):
        """Generate transaction description."""
        base_desc = random.choice(self.descriptions.get(transaction_type, ['Transaction']))

        if transaction_type in ['credit_sale', 'payment_customer']:
            entity = random.choice(self.customers)
            return f"{base_desc} - {entity}"

        if transaction_type in ['credit_purchase', 'payment_supplier']:
            entity = random.choice(self.suppliers)
            return f"{base_desc} - {entity}"

        return base_desc

    def generate_transaction(self, entry_num, date):
        """Generate a single random transaction."""
        # Select transaction type based on weights
        trans = random.choice(self.weighted_transactions)
        trans_type = trans['type']
        debit_code = trans['debit']
        credit_code = trans['credit']

        amount = self.generate_amount(trans_type)
        description = self.generate_description(trans_type)

        # Get account names
        debit_acc = self.coa.find_account_by_code(debit_code)
        credit_acc = self.coa.find_account_by_code(credit_code)

        entry_id = f"TXN_{date.strftime('%Y%m%d')}_{entry_num:06d}"

        # Create journal entry lines
        lines = [
            JournalEntry(
                date=date.strftime('%Y-%m-%d'),
                account_code=debit_acc['code'],
                account_name=debit_acc['name'],
                debit=amount,
                credit=0,
                description=description,
                reference=f'JE-{date.strftime("%Y%m")}-{entry_num:04d}',
                entry_id=entry_id
            ),
            JournalEntry(
                date=date.strftime('%Y-%m-%d'),
                account_code=credit_acc['code'],
                account_name=credit_acc['name'],
                debit=0,
                credit=amount,
                description=description,
                reference=f'JE-{date.strftime("%Y%m")}-{entry_num:04d}',
                entry_id=entry_id
            )
        ]

        return lines

    def generate_batch(self, count=200, start_days_ago=90, end_days_ago=0):
        """Generate a batch of random transactions."""
        end_date = datetime.now() - timedelta(days=end_days_ago)
        start_date = datetime.now() - timedelta(days=start_days_ago)

        print(f"Generating {count} random transactions...")
        print(f"Date range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
        print()

        all_lines = []
        entry_num = 1

        for i in range(count):
            date = self.get_random_date(start_date, end_date)
            lines = self.generate_transaction(entry_num, date)
            all_lines.extend(lines)
            entry_num += 1

            if (i + 1) % 50 == 0:
                print(f"  Generated {i + 1} transactions...")

        print()
        print(f"Total journal entry lines: {len(all_lines)}")
        print("Posting to ledger...")

        # Post to ledger
        posted = 0
        for i in range(0, len(all_lines), 100):
            batch = all_lines[i:i + 100]
            result = self.ledger.post_batch(batch)
            if not result.get('errors'):
                posted += len(batch)

            if ((i // 100) + 1) % 5 == 0:
                print(f"  Posted {posted} lines...")

        print()
        print('=' * 60)
        print("GENERATION COMPLETE")
        print('=' * 60)
        print(f"Transactions generated: {count}")
        print(f"Lines posted: {posted}")

        # Show summary
        cursor = self.ledger.conn.cursor()
        cursor.execute("SELECT COUNT(DISTINCT entry_id) FROM journal_entries")
        total_entries = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM journal_entries")
        total_lines = cursor.fetchone()[0]

        cursor.execute("SELECT MIN(date), MAX(date) FROM journal_entries")
        min_date, max_date = cursor.fetchone()

        print()
        print("LEDGER SUMMARY:")
        print(f"  Total journal entries: {total_entries}")
        print(f"  Total line items: {total_lines}")
        print(f"  Date range: {min_date} to {max_date}")


def main():
    """Main entry point."""
    generator = SimpleTransactionGenerator()

    # Generate 200 transactions over the past 90 days
    generator.generate_batch(count=200, start_days_ago=90, end_days_ago=0)

    print()
    print("✅ Transaction generation complete!")
    print()
    print("To view in web interface:")
    print("  python3 web_app.py")
    print()


if __name__ == '__main__':
    main()
