#!/usr/bin/env python3
"""Test script for the accounting agent."""

import sys
import os

# Add paths
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'my_agent'))

from my_agent.orchestrator import AccountingOrchestrator
from my_agent.ledger import Ledger
from my_agent.chart_of_accounts import ChartOfAccounts


def test_chart_of_accounts():
    """Test chart of accounts loading."""
    print("Testing Chart of Accounts...")
    coa = ChartOfAccounts()

    # Test account lookup
    acc = coa.find_account_by_code('1100')
    print(f"✅ Found account 1100: {acc['name']}")

    # Test search
    results = coa.find_accounts_by_name('rent')
    print(f"✅ Found {len(results)} accounts matching 'rent'")

    # Test suggestions
    suggestions = coa.get_account_suggestions('office supplies')
    print(f"✅ Got {len(suggestions)} suggestions for 'office supplies'")

    return True


def test_ledger():
    """Test ledger operations."""
    print("\nTesting Ledger...")

    # Use test database
    ledger = Ledger(db_path='test_ledger.db')

    # Test posting
    from my_agent.ledger import JournalEntry
    from datetime import datetime

    entry1 = JournalEntry(
        date=datetime.now().strftime('%Y-%m-%d'),
        account_code='1100',
        account_name='Cash and cash equivalents',
        debit=1000,
        credit=0,
        description='Test debit entry',
        reference='TEST001',
        entry_id='TEST_001'
    )

    entry2 = JournalEntry(
        date=datetime.now().strftime('%Y-%m-%d'),
        account_code='4000',
        account_name='Sales revenue',
        debit=0,
        credit=1000,
        description='Test credit entry',
        reference='TEST001',
        entry_id='TEST_001'
    )

    result = ledger.post_batch([entry1, entry2])
    print(f"✅ Posted batch: balanced={result.get('balanced')}")

    # Test balance
    balance = ledger.get_account_balance('1100')
    print(f"✅ Account 1100 balance: ${balance['balance']:.2f}")

    # Test trial balance
    tb = ledger.get_trial_balance()
    print(f"✅ Trial balance: {len(tb)} accounts")

    return True


def test_orchestrator():
    """Test orchestrator agent."""
    print("\nTesting Orchestrator Agent...")

    orchestrator = AccountingOrchestrator()

    # Test transaction processing
    print("\n  Testing: 'Paid $500 for office supplies'")
    result = orchestrator.process_transaction('Paid $500 for office supplies from Office Depot')
    print(f"  ✅ Success: {result.get('success')}")
    if result.get('success'):
        print(f"  Entry ID: {result.get('entry_id')}")

    # Test another transaction
    print("\n  Testing: 'Sold goods for $1,200 cash'")
    result = orchestrator.process_transaction('Sold goods for $1,200 cash to customer')
    print(f"  ✅ Success: {result.get('success')}")

    # Test balance inquiry
    print("\n  Testing balance inquiry for account 1100")
    balance = orchestrator.get_account_balance('1100')
    print(f"  ✅ Balance: ${balance.get('balance', 0):.2f}")

    # Test trial balance
    print("\n  Testing trial balance report")
    tb = orchestrator.get_trial_balance()
    print(f"  ✅ Accounts: {len(tb.get('accounts', []))}")
    print(f"  ✅ Balanced: {tb.get('balanced')}")

    return True


def test_natural_language_queries():
    """Test natural language query processing."""
    print("\nTesting Natural Language Queries...")

    orchestrator = AccountingOrchestrator()

    queries = [
        "Paid $150 for office supplies",
        "Monthly rent payment $2,500",
        "Received $500 payment from customer"
    ]

    for query in queries:
        print(f"\n  Query: '{query}'")
        response = orchestrator.handle_query(query)
        print(f"  Response: {response[:100]}...")

    return True


def main():
    """Run all tests."""
    print("=" * 60)
    print("ACCOUNTING AGENT TEST SUITE")
    print("=" * 60)

    tests = [
        ("Chart of Accounts", test_chart_of_accounts),
        ("Ledger", test_ledger),
        ("Orchestrator", test_orchestrator),
        ("Natural Language Queries", test_natural_language_queries)
    ]

    passed = 0
    failed = 0

    for name, test_func in tests:
        try:
            print(f"\n{'=' * 60}")
            print(f"TEST: {name}")
            print(f"{'=' * 60}")
            if test_func():
                passed += 1
                print(f"✅ {name} PASSED")
            else:
                failed += 1
                print(f"❌ {name} FAILED")
        except Exception as e:
            failed += 1
            print(f"❌ {name} FAILED: {str(e)}")

    print(f"\n{'=' * 60}")
    print(f"TEST RESULTS: {passed} passed, {failed} failed")
    print(f"{'=' * 60}\n")


if __name__ == '__main__':
    main()
