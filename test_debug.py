#!/usr/bin/env python3
"""Debug test to see validation details."""

from my_agent.orchestrator import AccountingOrchestrator
from my_agent.chart_of_accounts import ChartOfAccounts
import json

print("=" * 60)
print("Debug Test - Empty Chart of Accounts")
print("=" * 60)

# Reset
import os
if os.path.exists("ledger.db"):
    os.remove("ledger.db")
if os.path.exists("my_agent/custom_accounts.json"):
    os.remove("my_agent/custom_accounts.json")

# Test that chart is empty
coa = ChartOfAccounts()
print(f"\n1. Initial Chart: {len(coa.accounts)} accounts")

# Process transaction
orchestrator = AccountingOrchestrator()
print(f"\n2. Processing: 'Paid 5000 for office rent'")

# Add some debug output to see what's happening
from my_agent.agents import GLCodingAgent, ValidationAgent

# Test GL coding directly
agent = GLCodingAgent()
transaction_data = {
    'description': 'Paid 5000 for office rent',
    'amount': 5000.0,
    'date': '2024-01-15'
}

print(f"\n3. Testing GL Coding directly...")
coded = agent.code_transaction(transaction_data)
print(f"   Coded entry: {json.dumps(coded, indent=2, default=str)}")

print(f"\n4. Testing Validation...")
validator = ValidationAgent()
validation = validator.validate_entry(coded)
print(f"   Validation result: {json.dumps(validation, indent=2, default=str)}")
