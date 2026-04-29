#!/usr/bin/env python3
"""Reset the ledger with simplified chart of accounts."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'my_agent'))

from my_agent.ledger import Ledger, JournalEntry
from datetime import datetime
import shutil


def reset_ledger():
    """Reset the ledger database."""
    ledger_path = 'ledger.db'

    # Backup existing ledger if it exists
    if os.path.exists(ledger_path):
        backup_path = f'ledger_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.db'
        shutil.copy(ledger_path, backup_path)
        print(f'✅ Backed up existing ledger to: {backup_path}')

    # Create new ledger
    ledger = Ledger(db_path=ledger_path)

    print('✅ Created new ledger with simplified chart of accounts')
    print('\nAvailable accounts:')
    print('-' * 50)

    from my_agent.chart_of_accounts import ChartOfAccounts
    coa = ChartOfAccounts()

    for code, acc in sorted(coa.accounts.items()):
        print(f'  {acc["code"]} - {acc["name"]:25} {acc["normal_balance"]}')

    return ledger


def add_sample_transactions(ledger):
    """Add some sample transactions to demonstrate the simplified chart."""
    print('\n' + '=' * 70)
    print('ADDING SAMPLE TRANSACTIONS')
    print('=' * 70)

    sample_transactions = [
        # Owner investment
        [
            JournalEntry(
                date='2024-01-01',
                account_code='1100',
                account_name='Cash/Bank',
                debit=50000,
                credit=0,
                description='Initial investment by owner',
                reference='OWNER-001',
                entry_id='TXN_20240101_000001'
            ),
            JournalEntry(
                date='2024-01-01',
                account_code='3000',
                account_name="Owner's equity",
                debit=0,
                credit=50000,
                description='Initial investment by owner',
                reference='OWNER-001',
                entry_id='TXN_20240101_000001'
            )
        ],
        # Bank loan
        [
            JournalEntry(
                date='2024-01-05',
                account_code='1100',
                account_name='Cash/Bank',
                debit=20000,
                credit=0,
                description='Business loan from bank',
                reference='LOAN-001',
                entry_id='TXN_20240105_000002'
            ),
            JournalEntry(
                date='2024-01-05',
                account_code='2200',
                account_name='Loan',
                debit=0,
                credit=20000,
                description='Business loan from bank',
                reference='LOAN-001',
                entry_id='TXN_20240105_000002'
            )
        ],
        # Credit sale
        [
            JournalEntry(
                date='2024-01-10',
                account_code='1200',
                account_name='Accounts receivable',
                debit=5000,
                credit=0,
                description='Credit sale to ABC Corp',
                reference='INV-001',
                entry_id='TXN_20240110_000003'
            ),
            JournalEntry(
                date='2024-01-10',
                account_code='4000',
                account_name='Revenue',
                debit=0,
                credit=5000,
                description='Credit sale to ABC Corp',
                reference='INV-001',
                entry_id='TXN_20240110_000003'
            )
        ],
        # Cash sale
        [
            JournalEntry(
                date='2024-01-12',
                account_code='1100',
                account_name='Cash/Bank',
                debit=2500,
                credit=0,
                description='Cash sales',
                reference='SALE-001',
                entry_id='TXN_20240112_000004'
            ),
            JournalEntry(
                date='2024-01-12',
                account_code='4000',
                account_name='Revenue',
                debit=0,
                credit=2500,
                description='Cash sales',
                reference='SALE-001',
                entry_id='TXN_20240112_000004'
            )
        ],
        # Purchase on credit
        [
            JournalEntry(
                date='2024-01-15',
                account_code='5000',
                account_name='COGS',
                debit=3000,
                credit=0,
                description='Inventory purchase on credit',
                reference='PO-001',
                entry_id='TXN_20240115_000005'
            ),
            JournalEntry(
                date='2024-01-15',
                account_code='2000',
                account_name='Accounts payable',
                debit=0,
                credit=3000,
                description='Inventory purchase on credit',
                reference='PO-001',
                entry_id='TXN_20240115_000005'
            )
        ],
        # Operating expense
        [
            JournalEntry(
                date='2024-01-20',
                account_code='6000',
                account_name='Operating expenses',
                debit=1500,
                credit=0,
                description='Monthly rent payment',
                reference='EXP-001',
                entry_id='TXN_20240120_000006'
            ),
            JournalEntry(
                date='2024-01-20',
                account_code='1100',
                account_name='Cash/Bank',
                debit=0,
                credit=1500,
                description='Monthly rent payment',
                reference='EXP-001',
                entry_id='TXN_20240120_000006'
            )
        ],
        # Receive payment
        [
            JournalEntry(
                date='2024-01-25',
                account_code='1100',
                account_name='Cash/Bank',
                debit=5000,
                credit=0,
                description='Payment received from ABC Corp',
                reference='PAY-001',
                entry_id='TXN_20240125_000007'
            ),
            JournalEntry(
                date='2024-01-25',
                account_code='1200',
                account_name='Accounts receivable',
                debit=0,
                credit=5000,
                description='Payment received from ABC Corp',
                reference='PAY-001',
                entry_id='TXN_20240125_000007'
            )
        ],
        # Pay supplier
        [
            JournalEntry(
                date='2024-01-28',
                account_code='2000',
                account_name='Accounts payable',
                debit=3000,
                credit=0,
                description='Payment to supplier',
                reference='SUPP-001',
                entry_id='TXN_20240128_000008'
            ),
            JournalEntry(
                date='2024-01-28',
                account_code='1100',
                account_name='Cash/Bank',
                debit=0,
                credit=3000,
                description='Payment to supplier',
                reference='SUPP-001',
                entry_id='TXN_20240128_000008'
            )
        ]
    ]

    for entries in sample_transactions:
        result = ledger.post_batch(entries)
        if result.get('balanced'):
            print(f'✅ Posted: {entries[0].description}')
        else:
            print(f'❌ Failed: {entries[0].description}')

    print('\n' + '=' * 70)
    print('TRIAL BALANCE')
    print('=' * 70)

    balances = ledger.get_trial_balance()
    total_debits = sum(b['debit_total'] for b in balances)
    total_credits = sum(b['credit_total'] for b in balances)

    print(f'\n{"Account":12} {"Name":25} {"Debit":>12} {"Credit":>12} {"Balance":>12}')
    print('-' * 75)

    for b in balances:
        if b['debit_total'] > 0 or b['credit_total'] > 0:
            print(f'{b["account_code"]:12} {b["account_name"][:23]:25} ${b["debit_total"]:>10.2f} ${b["credit_total"]:>10.2f} ${b["balance"]:>10.2f}')

    print('-' * 75)
    print(f'{"TOTAL":12} {"":25} ${total_debits:>10.2f} ${total_credits:>10.2f}')
    print(f'\nBalanced: {"✅ YES" if abs(total_debits - total_credits) < 0.01 else "❌ NO"}')


def main():
    """Main entry point."""
    print('=' * 70)
    print('RESET LEDGER WITH SIMPLIFIED CHART OF ACCOUNTS')
    print('=' * 70)
    print()

    response = input('This will reset your ledger. Continue? (yes/no): ').lower()
    if response not in ['yes', 'y']:
        print('Cancelled.')
        return

    # Reset ledger
    ledger = reset_ledger()

    # Add sample transactions
    response = input('\nAdd sample transactions? (yes/no): ').lower()
    if response in ['yes', 'y']:
        add_sample_transactions(ledger)

    print('\n✅ Ledger reset complete!')
    print('\nStart the web server to view:')
    print('  python3 web_app.py')


if __name__ == '__main__':
    main()
