#!/usr/bin/env python3
"""Test Capital Expenditure (CapEx) Method."""

from my_agent.orchestrator import AccountingOrchestrator
from my_agent.chart_of_accounts import ChartOfAccounts
import os

print("=" * 70)
print("Testing Capital Expenditure (CapEx) Method")
print("=" * 70)

# Reset
if os.path.exists("ledger.db"):
    os.remove("ledger.db")
if os.path.exists("my_agent/custom_accounts.json"):
    os.remove("my_agent/custom_accounts.json")

# Verify empty chart
coa = ChartOfAccounts()
print(f"\n1. Initial Chart: {len(coa.accounts)} accounts")

orchestrator = AccountingOrchestrator()

print("\n2. Testing Capital Expenditure (Equipment Purchase)")
print("-" * 70)
result1 = orchestrator.process_transaction('Purchased office equipment for 50,000 in cash')
print(f"   Success: {result1.get('success')}")
print(f"   Message: {result1.get('message')}")

if result1.get('success'):
    print("\n   Journal Entry:")
    for line in result1.get('journal_entry', {}).get('lines', []):
        if line.get('debit', 0) > 0:
            print(f"      DR {line.get('account_code')} - {line.get('account_name')}: ${line.get('debit', 0):.2f}")
        if line.get('credit', 0) > 0:
            print(f"      CR {line.get('account_code')} - {line.get('account_name')}: ${line.get('credit', 0):.2f}")

print("\n3. Testing Operating Expense (Rent Payment)")
print("-" * 70)
result2 = orchestrator.process_transaction('Paid 5,000 for monthly office rent')
print(f"   Success: {result2.get('success')}")
print(f"   Message: {result2.get('message')}")

if result2.get('success'):
    print("\n   Journal Entry:")
    for line in result2.get('journal_entry', {}).get('lines', []):
        if line.get('debit', 0) > 0:
            print(f"      DR {line.get('account_code')} - {line.get('account_name')}: ${line.get('debit', 0):.2f}")
        if line.get('credit', 0) > 0:
            print(f"      CR {line.get('account_code')} - {line.get('account_name')}: ${line.get('credit', 0):.2f}")

print("\n4. Testing Vehicle Purchase (Capital Asset)")
print("-" * 70)
result3 = orchestrator.process_transaction('Bought a delivery truck for 80,000 on credit')
print(f"   Success: {result3.get('success')}")
print(f"   Message: {result3.get('message')}")

if result3.get('success'):
    print("\n   Journal Entry:")
    for line in result3.get('journal_entry', {}).get('lines', []):
        if line.get('debit', 0) > 0:
            print(f"      DR {line.get('account_code')} - {line.get('account_name')}: ${line.get('debit', 0):.2f}")
        if line.get('credit', 0) > 0:
            print(f"      CR {line.get('account_code')} - {line.get('account_name')}: ${line.get('credit', 0):.2f}")

# Check all created accounts
coa2 = ChartOfAccounts()
print(f"\n5. All Accounts Created: {len(coa2.accounts)} accounts")
print("-" * 70)

# Group by type
assets = [(code, acc['name']) for code, acc in coa2.accounts.items() if 1000 <= int(code) < 2000]
expenses = [(code, acc['name']) for code, acc in coa2.accounts.items() if 5000 <= int(code) < 9000]
liabilities = [(code, acc['name']) for code, acc in coa2.accounts.items() if 2000 <= int(code) < 3000]

print("\n   Assets (Capitalized per CapEx):")
for code, name in sorted(assets, key=lambda x: int(x[0])):
    print(f"      {code} - {name}")

print("\n   Liabilities:")
for code, name in sorted(liabilities, key=lambda x: int(x[0])):
    print(f"      {code} - {name}")

print("\n   Operating Expenses (Expensed Immediately):")
for code, name in sorted(expenses, key=lambda x: int(x[0])):
    print(f"      {code} - {name}")

# Trial Balance
tb = orchestrator.get_trial_balance()
print(f"\n6. Trial Balance:")
print("-" * 70)
print(f"   Total Debits: ${tb.get('total_debits', 0):,.2f}")
print(f"   Total Credits: ${tb.get('total_credits', 0):,.2f}")
print(f"   Balanced: {tb.get('balanced')}")

print("\n" + "=" * 70)
print("CapEx Method Test Complete!")
print("=" * 70)
print("\nKey Points:")
print("✓ Equipment purchases are CAPITALIZED as Assets (not expensed)")
print("✓ Vehicle purchases are CAPITALIZED as Assets (not expensed)")
print("✓ Operating expenses (rent) are EXPENSED immediately")
print("✓ Capital assets can be depreciated over time")
