#!/usr/bin/env python3
"""Generate random accounting transactions for testing."""

import sys
import os
import random
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'my_agent'))

from my_agent.ledger import Ledger, JournalEntry
from my_agent.chart_of_accounts import ChartOfAccounts


class TransactionGenerator:
    """Generate realistic random accounting transactions."""

    def __init__(self):
        self.ledger = Ledger()
        self.coa = ChartOfAccounts()

        # Define transaction templates
        self.transaction_types = [
            # Cash sales
            {'type': 'cash_sale', 'debit': '1100', 'credit': '4000', 'weight': 15},
            {'type': 'cash_sale', 'debit': '1100', 'credit': '4010', 'weight': 10},

            # Credit sales
            {'type': 'credit_sale', 'debit': '1200', 'credit': '4000', 'weight': 12},
            {'type': 'credit_sale', 'debit': '1200', 'credit': '4010', 'weight': 8},

            # Cash purchases
            {'type': 'cash_purchase', 'debit': '1300', 'credit': '1100', 'weight': 5},
            {'type': 'cash_purchase', 'debit': '5010', 'credit': '1100', 'weight': 3},

            # Credit purchases
            {'type': 'credit_purchase', 'debit': '1300', 'credit': '2000', 'weight': 6},
            {'type': 'credit_purchase', 'debit': '1310', 'credit': '2000', 'weight': 4},

            # Payments to suppliers
            {'type': 'payment_supplier', 'debit': '2000', 'credit': '1100', 'weight': 8},
            {'type': 'payment_supplier', 'debit': '2010', 'credit': '1100', 'weight': 3},

            # Payments from customers
            {'type': 'payment_customer', 'debit': '1100', 'credit': '1200', 'weight': 10},

            # Operating expenses
            {'type': 'expense', 'debit': '6000', 'credit': '1100', 'weight': 6},  # Salaries
            {'type': 'expense', 'debit': '6020', 'credit': '1100', 'weight': 5},  # Rent
            {'type': 'expense', 'debit': '6030', 'credit': '1100', 'weight': 4},  # Utilities
            {'type': 'expense', 'debit': '6040', 'credit': '2000', 'weight': 7},  # Office supplies (credit)
            {'type': 'expense', 'debit': '6040', 'credit': '1100', 'weight': 4},  # Office supplies (cash)
            {'type': 'expense', 'debit': '6050', 'credit': '1100', 'weight': 3},  # Travel
            {'type': 'expense', 'debit': '6060', 'credit': '1100', 'weight': 2},  # Advertising
            {'type': 'expense', 'debit': '6070', 'credit': '1100', 'weight': 3},  # Repairs
            {'type': 'expense', 'debit': '6080', 'credit': '1100', 'weight': 2},  # Insurance
            {'type': 'expense', 'debit': '6090', 'credit': '1100', 'weight': 2},  # Professional fees
            {'type': 'expense', 'debit': '6100', 'credit': '1660', 'weight': 1},  # Depreciation
            {'type': 'expense', 'debit': '6130', 'credit': '1100', 'weight': 4},  # Bank charges
            {'type': 'expense', 'debit': '6140', 'credit': '1100', 'weight': 3},  # Software

            # Finance costs
            {'type': 'finance', 'debit': '7000', 'credit': '1100', 'weight': 3},  # Interest expense
            {'type': 'finance', 'debit': '2040', 'credit': '1100', 'weight': 1},  # Interest payable

            # Income
            {'type': 'income', 'debit': '1100', 'credit': '4200', 'weight': 3},  # Interest income
            {'type': 'income', 'debit': '1100', 'credit': '4030', 'weight': 2},  # Rental income
            {'type': 'income', 'debit': '1100', 'credit': '4040', 'weight': 2},  # Commission

            # Equity
            {'type': 'equity', 'debit': '1100', 'credit': '3000', 'weight': 2},  # Capital investment
            {'type': 'equity', 'debit': '3000', 'credit': '1100', 'weight': 1},  # Drawings
        ]

        # Build weighted list
        self.weighted_transactions = []
        for t in self.transaction_types:
            self.weighted_transactions.extend([t] * t['weight'])

        # Transaction descriptions
        self.descriptions = {
            'cash_sale': [
                'Cash sale of goods', 'Retail sale', 'Over-the-counter sale',
                'Cash sales transaction', 'Store sale'
            ],
            'credit_sale': [
                'Credit sale to customer', 'Invoice sale', 'Terms sale',
                'Credit sales transaction', 'Customer invoice'
            ],
            'cash_purchase': [
                'Cash purchase of materials', 'Inventory purchase (cash)',
                'Stock purchase', 'Materials bought'
            ],
            'credit_purchase': [
                'Credit purchase from supplier', 'Inventory on credit',
                'Materials purchased on account', 'Stock purchase on terms'
            ],
            'payment_supplier': [
                'Payment to supplier', 'Supplier payment', 'Accounts payable settlement',
                'Vendor payment', 'Invoice payment to supplier'
            ],
            'payment_customer': [
                'Payment received from customer', 'Customer payment',
                'Accounts receivable collection', 'Receipt from customer'
            ],
            'expense': [
                'Monthly expense payment', 'Operating expense',
                'Business expense payment', 'Regular expense'
            ],
            'finance': [
                'Interest payment', 'Finance charge', 'Loan interest',
                'Bank interest expense'
            ],
            'income': [
                'Interest received', 'Investment income',
                'Rental income received', 'Commission earned'
            ],
            'equity': [
                'Owner investment', 'Capital contribution',
                'Owner withdrawal', 'Drawings'
            ]
        }

        # Customer and supplier names
        self.customers = [
            'ABC Corporation', 'XYZ Ltd', 'Tech Solutions Inc', 'Global Services',
            'Prime Contractors', 'Metro Industries', 'Pacific Traders',
            'Atlantic Corp', 'Summit Partners', 'Valley Enterprises',
            'Citywide Supplies', 'Regional Distributors', 'National Retailers',
            'International Wholesalers', 'Local Markets', 'Direct Buyers'
        ]

        self.suppliers = [
            'Supply Co', 'Materials Inc', 'Equipment Ltd', 'Services Group',
            'Vendor Partners', 'Distributor Pro', 'Wholesale Direct',
            'Industrial Supplies', 'Office Depot', 'Tech Suppliers',
            'Building Materials Co', 'Equipment Rentals', 'Service Providers',
            'Global Sources', 'Trade Partners'
        ]

    def get_random_date(self, start_date, end_date):
        """Get random date within range."""
        days_between = (end_date - start_date).days
        random_days = random.randint(0, days_between)
        return start_date + timedelta(days=random_days)

    def generate_amount(self, transaction_type):
        """Generate realistic transaction amount."""
        ranges = {
            'cash_sale': (50, 5000),
            'credit_sale': (100, 10000),
            'cash_purchase': (100, 5000),
            'credit_purchase': (200, 15000),
            'payment_supplier': (500, 8000),
            'payment_customer': (200, 5000),
            'expense': (50, 3000),
            'finance': (25, 500),
            'income': (50, 1000),
            'equity': (1000, 10000)
        }

        min_amt, max_amt = ranges.get(transaction_type, (50, 1000))
        return round(random.uniform(min_amt, max_amt), 2)

    def generate_description(self, transaction_type):
        """Generate transaction description."""
        base_desc = random.choice(self.descriptions.get(transaction_type, ['Transaction']))

        # Add customer/supplier context
        if transaction_type in ['credit_sale', 'payment_customer']:
            entity = random.choice(self.customers)
            return f"{base_desc} - {entity}"

        if transaction_type in ['credit_purchase', 'payment_supplier']:
            entity = random.choice(self.suppliers)
            return f"{base_desc} - {entity}"

        # Add detail for expenses
        if transaction_type == 'expense':
            details = ['for office operations', 'for business use', 'monthly payment',
                      'operational expense', 'business expense']
            return f"{base_desc} {random.choice(details)}"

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

        if not debit_acc:
            debit_acc = {'code': debit_code, 'name': 'Unknown Account'}
        if not credit_acc:
            credit_acc = {'code': credit_code, 'name': 'Unknown Account'}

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

    def generate_batch(self, count=1000, start_days_ago=365, end_days_ago=0):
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

            # Progress indicator
            if (i + 1) % 100 == 0:
                print(f"  Generated {i + 1} transactions...")

        print()
        print(f"Total journal entry lines: {len(all_lines)}")

        # Post to ledger in batches
        print("Posting to ledger...")
        batch_size = 100
        posted = 0
        failed = 0

        for i in range(0, len(all_lines), batch_size):
            batch = all_lines[i:i + batch_size]
            result = self.ledger.post_batch(batch)

            if result.get('errors'):
                failed += len(result.get('errors', []))
            else:
                posted += len(batch)

            if ((i // batch_size) + 1) % 10 == 0:
                print(f"  Posted {posted} lines...")

        print()
        print("=" * 60)
        print("GENERATION COMPLETE")
        print("=" * 60)
        print(f"Transactions generated: {count}")
        print(f"Lines posted to ledger: {posted}")
        print(f"Failed: {failed}")

        # Show summary stats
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

        return {
            'generated': count,
            'posted': posted,
            'failed': failed,
            'total_entries': total_entries,
            'total_lines': total_lines
        }


def main():
    """Main entry point."""
    generator = TransactionGenerator()

    # Generate 1000 transactions over the past year
    result = generator.generate_batch(
        count=1000,
        start_days_ago=365,
        end_days_ago=0
    )

    print()
    print("✅ Transaction generation complete!")
    print()
    print("To view the transactions:")
    print("  1. Start the web server: python3 web_app.py")
    print("  2. Open: http://localhost:5000")
    print()


if __name__ == '__main__':
    main()
