#!/usr/bin/env python3
"""Test script to verify empty chart of accounts functionality."""

from my_agent.orchestrator import AccountingOrchestrator
from my_agent.chart_of_accounts import ChartOfAccounts

print("=" * 60)
print("Testing Empty Chart of Accounts")
print("=" * 60)

# Test that chart is empty
coa = ChartOfAccounts()
print(f"\n1. Initial Chart of Accounts: {len(coa.accounts)} accounts")
print(f"   Account codes: {list(coa.accounts.keys())}")

# Test processing a transaction
orchestrator = AccountingOrchestrator()
print(f"\n2. Ledger initialized")

# Process a transaction
print(f"\n3. Processing transaction: 'Paid 5000 for office rent'")
result = orchestrator.process_transaction('Paid 5000 for office rent')
print(f"   Success: {result.get('success')}")
print(f"   Message: {result.get('message')}")

# Check accounts created
coa2 = ChartOfAccounts()
print(f"\n4. Accounts after transaction: {len(coa2.accounts)} accounts")
for code, acc in coa2.accounts.items():
    print(f"   {code} - {acc['name']} ({acc['normal_balance']})")

# Get trial balance
tb = orchestrator.get_trial_balance()
print(f"\n5. Trial Balance:")
print(f"   Total Debits: ${tb.get('total_debits', 0):.2f}")
print(f"   Total Credits: ${tb.get('total_credits', 0):.2f}")
print(f"   Balanced: {tb.get('balanced')}")

# Test another transaction
print(f"\n6. Processing transaction: 'Received 10000 from customer for services'")
result2 = orchestrator.process_transaction('Received 10000 from customer for services')
print(f"   Success: {result2.get('success')}")
print(f"   Message: {result2.get('message')}")

# Check accounts again
coa3 = ChartOfAccounts()
print(f"\n7. Accounts after second transaction: {len(coa3.accounts)} accounts")
for code, acc in coa3.accounts.items():
    print(f"   {code} - {acc['name']} ({acc['normal_balance']})")

# Final trial balance
tb2 = orchestrator.get_trial_balance()
print(f"\n8. Final Trial Balance:")
print(f"   Total Debits: ${tb2.get('total_debits', 0):.2f}")
print(f"   Total Credits: ${tb2.get('total_credits', 0):.2f}")
print(f"   Balanced: {tb2.get('balanced')}")

print("\n" + "=" * 60)
print("Test Complete!")
print("=" * 60)
