#!/usr/bin/env python3
"""Simple demo of the accounting agent without requiring Google API."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'my_agent'))

from my_agent.ledger import Ledger, JournalEntry
from my_agent.chart_of_accounts import ChartOfAccounts, suggest_accounts_from_description
from datetime import datetime


def print_section(title):
    """Print a section header."""
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}\n")


def demo_chart_of_accounts():
    """Demonstrate chart of accounts functionality."""
    print_section("CHART OF ACCOUNTS")

    coa = ChartOfAccounts()
    print(f"✅ Loaded {len(coa.accounts)} accounts\n")

    # Look up specific accounts
    print("Account Lookups:")
    print(f"  1100: {coa.format_account_for_display('1100')}")
    print(f"  4000: {coa.format_account_for_display('4000')}")
    print(f"  6000: {coa.format_account_for_display('6000')}")

    # Search for accounts
    print("\nSearch Results for 'rent':")
    for acc in coa.find_accounts_by_name('rent')[:5]:
        print(f"  {acc['code']} - {acc['name']}")


def demo_account_suggestions():
    """Demonstrate account suggestion from descriptions."""
    print_section("ACCOUNT SUGGESTIONS")

    coa = ChartOfAccounts()

    transactions = [
        "Paid $500 for office supplies",
        "Monthly rent payment $2,500",
        "Salary payment $3,000",
        "Sold goods for $1,200 cash",
        "Purchased inventory $5,000 on credit"
    ]

    for txn in transactions:
        print(f"Transaction: {txn}")
        suggestions = suggest_accounts_from_description(txn, coa)
        print(f"  Suggested Debit:  {suggestions.get('debit', [])}")
        print(f"  Suggested Credit: {suggestions.get('credit', [])}")
        print()


def demo_ledger():
    """Demonstrate ledger operations."""
    print_section("LEDGER OPERATIONS")

    # Create a new ledger
    ledger = Ledger(db_path='demo_ledger.db')

    # Post some sample transactions
    transactions = [
        [
            JournalEntry(
                date='2024-01-15',
                account_code='1100',
                account_name='Cash and cash equivalents',
                debit=5000,
                credit=0,
                description='Initial investment',
                reference='INV001',
                entry_id='TXN_001'
            ),
            JournalEntry(
                date='2024-01-15',
                account_code='3000',
                account_name="Owner's capital",
                debit=0,
                credit=5000,
                description='Initial investment',
                reference='INV001',
                entry_id='TXN_001'
            )
        ],
        [
            JournalEntry(
                date='2024-01-16',
                account_code='6040',
                account_name='Office supplies expense',
                debit=150,
                credit=0,
                description='Office supplies from Office Depot',
                reference='ST-101',
                entry_id='TXN_002'
            ),
            JournalEntry(
                date='2024-01-16',
                account_code='1100',
                account_name='Cash and cash equivalents',
                debit=0,
                credit=150,
                description='Office supplies from Office Depot',
                reference='ST-101',
                entry_id='TXN_002'
            )
        ],
        [
            JournalEntry(
                date='2024-01-17',
                account_code='1200',
                account_name='Accounts receivable',
                debit=1200,
                credit=0,
                description='Credit sale to customer',
                reference='INV-2024-001',
                entry_id='TXN_003'
            ),
            JournalEntry(
                date='2024-01-17',
                account_code='4000',
                account_name='Sales revenue',
                debit=0,
                credit=1200,
                description='Credit sale to customer',
                reference='INV-2024-001',
                entry_id='TXN_003'
            )
        ]
    ]

    for entries in transactions:
        result = ledger.post_batch(entries)
        if result.get('balanced'):
            print(f"✅ Posted entry {entries[0].entry_id}: {entries[0].description}")
        else:
            print(f"❌ Failed to post entry {entries[0].entry_id}")

    # Display account balances
    print("\n📊 Account Balances:")
    for code in ['1100', '1200', '3000', '4000', '6040']:
        balance = ledger.get_account_balance(code)
        if balance:
            print(f"  {code} - {balance['account_name'][:30]:30} ${balance['balance']:>10.2f} {balance['normal_balance']}")

    # Display trial balance
    print("\n📊 Trial Balance:")
    tb = ledger.get_trial_balance()
    total_debits = sum(b['debit_total'] for b in tb)
    total_credits = sum(b['credit_total'] for b in tb)
    print(f"  Total Debits:  ${total_debits:,.2f}")
    print(f"  Total Credits: ${total_credits:,.2f}")
    print(f"  Balanced: {'✅ Yes' if abs(total_debits - total_credits) < 0.01 else '❌ No'}")


def demo_transaction_parsing():
    """Demonstrate transaction parsing."""
    print_section("TRANSACTION PARSING")

    import re

    transactions = [
        "Paid $500 for office supplies from Office Depot",
        "Received $1,200 from customer for invoice #1234",
        "Monthly rent payment $2,500 for January",
        "Salary payment $3,000 for July payroll"
    ]

    coa = ChartOfAccounts()

    for txn in transactions:
        print(f"Input: {txn}")

        # Extract amount
        amounts = re.findall(r'\$?(\d+,?\d*\.?\d*)', txn)
        amount = float(amounts[0].replace(',', '')) if amounts else 0.0

        # Get account suggestions
        suggestions = suggest_accounts_from_description(txn, coa)
        debit_acc = suggestions.get('debit', ['6040'])[0] if suggestions.get('debit') else '6040'
        credit_acc = suggestions.get('credit', ['2000'])[0] if suggestions.get('credit') else '2000'

        # Smart defaults
        desc_lower = txn.lower()
        if 'cash' in desc_lower and 'received' in desc_lower:
            debit_acc = '1100'
            credit_acc = '1200'
        elif 'cash' in desc_lower and 'paid' in desc_lower:
            debit_acc = '6040'  # Default expense
            credit_acc = '1100'
        elif 'rent' in desc_lower:
            debit_acc = '6020'
        elif 'salary' in desc_lower:
            debit_acc = '6000'

        debit_name = coa.format_account_for_display(debit_acc)
        credit_name = coa.format_account_for_display(credit_acc)

        print(f"  Amount: ${amount:.2f}")
        print(f"  Debit:  {debit_name}")
        print(f"  Credit: {credit_name}")
        print()


def main():
    """Run all demos."""
    print("\n" + "=" * 60)
    print("  ACCOUNTING AGENT DEMO")
    print("  AI-Powered Double-Entry Bookkeeping")
    print("=" * 60)

    demo_chart_of_accounts()
    demo_account_suggestions()
    demo_transaction_parsing()
    demo_ledger()

    print_section("DEMO COMPLETE")
    print("The accounting agent is ready to use!")
    print("\nTo run the interactive CLI:")
    print("  python3 cli.py")
    print("\nTo run tests:")
    print("  python3 test_agent.py")
    print()


if __name__ == '__main__':
    main()
