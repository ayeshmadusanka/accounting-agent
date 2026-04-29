"""Orchestration agent that coordinates accounting workflows."""

try:
    from google.adk.agents.llm_agent import Agent
    GOOGLE_API_AVAILABLE = True
except ImportError:
    GOOGLE_API_AVAILABLE = False
    class Agent:
        def __init__(self, model, name, description, instruction):
            self.model = model
            self.name = name
            self.description = description
            self.instruction = instruction

from typing import Dict, List, Any, Optional
import json
import uuid
import re
from datetime import datetime

from .ledger import Ledger, JournalEntry
from .chart_of_accounts import ChartOfAccounts
from .agents import (
    TransactionExtractionAgent,
    GLCodingAgent,
    ValidationAgent,
    ReconciliationAgent,
    GOOGLE_API_AVAILABLE
)


class AccountingOrchestrator(Agent):
    """Main orchestrator agent for accounting workflows."""

    def __init__(self, model: str = 'gemini-2.5-flash'):
        super().__init__(
            model=model,
            name='accounting_orchestrator',
            description='Orchestrates accounting workflows including transaction processing, validation, and reconciliation.',
            instruction=self._get_instruction()
        )

        # Initialize ledger and chart of accounts (using object.__setattr__ to bypass Pydantic)
        object.__setattr__(self, 'ledger', Ledger())
        object.__setattr__(self, 'coa', ChartOfAccounts())

        # Initialize specialized agents
        object.__setattr__(self, 'extraction_agent', TransactionExtractionAgent(model))
        object.__setattr__(self, 'coding_agent', GLCodingAgent(model))
        object.__setattr__(self, 'validation_agent', ValidationAgent(model))
        object.__setattr__(self, 'reconciliation_agent', ReconciliationAgent(model))

    def _get_instruction(self) -> str:
        return """
        You are an Accounting Orchestrator Agent. You coordinate accounting workflows involving transaction processing, validation, and reporting.

        Your responsibilities:
        1. Understand user requests (transaction entry, queries, reports)
        2. Route requests to appropriate specialized agents
        3. Coordinate multi-step workflows
        4. Present results clearly to users

        Available commands:
        - "post transaction": Process a new transaction
        - "get balance": Get account balance
        - "trial balance": Get trial balance report
        - "account entries": Get entries for an account
        - "reconcile": Reconcile with external data

        Always provide clear, actionable responses with specific amounts and account codes.
        """

    def process_transaction(self, transaction_text: str) -> Dict[str, Any]:
        """Process a transaction from natural language text."""
        print(f"📝 Processing transaction: {transaction_text}")

        # Step 1: Extract structured data
        print("🔍 Extracting transaction data...")
        extracted = self.extraction_agent.extract(transaction_text)

        # Step 2: Code to GL accounts
        print("📊 Coding to GL accounts...")
        coded = self.coding_agent.code_transaction(extracted)

        if coded.get('error'):
            return {
                'success': False,
                'message': coded.get('message', 'Failed to code transaction'),
                'extracted_data': extracted
            }

        # Generate entry ID
        entry_id = f"TXN_{datetime.now().strftime('%Y%m%d')}_{uuid.uuid4().hex[:6]}"

        # Step 3: Validate
        print("✅ Validating entry...")
        coded['entry_id'] = entry_id
        validation = self.validation_agent.validate_entry(coded)

        if not validation.get('valid'):
            return {
                'success': False,
                'message': 'Validation failed',
                'validation_errors': validation.get('errors', []),
                'coded_entry': coded
            }

        # Step 4: Post to ledger
        print("💾 Posting to ledger...")
        journal_entries = []
        for line in coded.get('lines', []):
            entry = JournalEntry(
                date=coded.get('date', datetime.now().strftime('%Y-%m-%d')),
                account_code=line.get('account_code'),
                account_name=line.get('account_name', ''),
                debit=line.get('debit', 0),
                credit=line.get('credit', 0),
                description=coded.get('description', ''),
                reference=entry_id,
                entry_id=entry_id
            )
            journal_entries.append(entry)

        result = self.ledger.post_batch(journal_entries)

        if result.get('errors'):
            return {
                'success': False,
                'message': 'Failed to post to ledger',
                'errors': result['errors']
            }

        return {
            'success': True,
            'entry_id': entry_id,
            'message': f'Transaction posted successfully',
            'posted': result['success'],
            'balanced': result.get('balanced', True),
            'transaction': coded.get('description'),
            'entries': [
                {
                    'account_name': line.get('account_name', ''),
                    'account_code': line.get('account_code', ''),
                    'type': 'debit' if float(line.get('debit', 0) or 0) > 0 else 'credit',
                    'debit': float(line.get('debit', 0) or 0),
                    'credit': float(line.get('credit', 0) or 0),
                    'is_new_account': bool(line.get('is_new_account', False))
                }
                for line in coded.get('lines', [])
            ],
            'journal_entry': {
                'entry_id': entry_id,
                'date': coded.get('date'),
                'description': coded.get('description'),
                'lines': coded.get('lines', [])
            },
            'validation': validation
        }

    def get_account_balance(self, account_code: str) -> Dict[str, Any]:
        """Get balance for a specific account."""
        balance = self.ledger.get_account_balance(account_code)

        if not balance:
            return {
                'success': False,
                'message': f'Account {account_code} not found'
            }

        return {
            'success': True,
            'account_code': balance['account_code'],
            'account_name': balance['account_name'],
            'debit_total': balance['debit_total'],
            'credit_total': balance['credit_total'],
            'balance': balance['balance'],
            'normal_balance': balance['normal_balance']
        }

    def get_trial_balance(self) -> Dict[str, Any]:
        """Generate trial balance report."""
        balances = self.ledger.get_trial_balance()

        total_debits = sum(b['debit_total'] for b in balances)
        total_credits = sum(b['credit_total'] for b in balances)

        return {
            'success': True,
            'generated_at': datetime.now().isoformat(),
            'total_debits': total_debits,
            'total_credits': total_credits,
            'balanced': abs(total_debits - total_credits) < 0.01,
            'accounts': balances
        }

    def get_account_entries(self, account_code: str) -> Dict[str, Any]:
        """Get all entries for an account."""
        entries = self.ledger.get_entries_by_account(account_code)

        return {
            'success': True,
            'account_code': account_code,
            'entry_count': len(entries),
            'entries': entries
        }

    def get_account_suggestions(self, query: str) -> Dict[str, Any]:
        """Get account suggestions for a query."""
        suggestions = self.coa.get_account_suggestions(query)

        return {
            'success': True,
            'query': query,
            'suggestions': suggestions
        }

    def reconcile(self, statement_data: List[Dict]) -> Dict[str, Any]:
        """Reconcile ledger transactions with statement data."""
        # Get all ledger transactions
        ledger_transactions = []
        for balance in self.ledger.get_trial_balance():
            entries = self.ledger.get_entries_by_account(balance['account_code'])
            ledger_transactions.extend(entries)

        # Run reconciliation
        result = self.reconciliation_agent.reconcile(ledger_transactions, statement_data)

        return {
            'success': True,
            'reconciliation_date': datetime.now().isoformat(),
            'result': result
        }

    def handle_query(self, query: str) -> str:
        """Handle natural language queries."""
        query_lower = query.lower()

        # Transaction posting
        if any(word in query_lower for word in ['post', 'record', 'enter', 'add transaction']):
            result = self.process_transaction(query)
            return self._format_result(result)

        # Balance query
        if 'balance' in query_lower and 'trial' not in query_lower:
            # Extract account code
            import re
            code_match = re.search(r'\d{4}', query)
            if code_match:
                result = self.get_account_balance(code_match.group())
                return self._format_result(result)
            else:
                # Search for account by name
                suggestions = self.coa.get_account_suggestions(query)
                if suggestions:
                    result = self.get_account_balance(suggestions[0]['code'])
                    return self._format_result(result)
                return "No account found. Please specify account code or name."

        # Trial balance
        if 'trial balance' in query_lower:
            result = self.get_trial_balance()
            return self._format_trial_balance(result)

        # Account entries
        if 'entries' in query_lower or 'history' in query_lower:
            import re
            code_match = re.search(r'\d{4}', query)
            if code_match:
                result = self.get_account_entries(code_match.group())
                return self._format_entries(result)
            return "Please specify an account code."

        # Account lookup
        if 'account' in query_lower and any(word in query_lower for word in ['find', 'search', 'lookup']):
            result = self.get_account_suggestions(query)
            return self._format_suggestions(result)

        # Help
        if 'help' in query_lower:
            return self._get_help_text()

        # Default to processing as transaction
        result = self.process_transaction(query)
        return self._format_result(result)

    def _format_result(self, result: Dict) -> str:
        """Format result for display."""
        if result.get('success'):
            lines = []
            lines.append(f"✅ {result.get('message', 'Success')}")
            lines.append(f"Entry ID: {result.get('entry_id', 'N/A')}")

            if 'journal_entry' in result:
                je = result['journal_entry']
                lines.append(f"\nDate: {je.get('date', 'N/A')}")
                lines.append(f"Description: {je.get('description', 'N/A')}")
                lines.append("\nJournal Entry Lines:")

                for line in je.get('lines', []):
                    if line.get('debit', 0) > 0:
                        lines.append(f"  DR {line.get('account_code')} {line.get('account_name', '')}: ${line.get('debit', 0):.2f}")
                    if line.get('credit', 0) > 0:
                        lines.append(f"  CR {line.get('account_code')} {line.get('account_name', '')}: ${line.get('credit', 0):.2f}")

            return "\n".join(lines)
        else:
            return f"❌ Error: {result.get('message', 'Unknown error')}"

    def _format_trial_balance(self, result: Dict) -> str:
        """Format trial balance report."""
        lines = []
        lines.append("📊 TRIAL BALANCE")
        lines.append(f"Generated: {result.get('generated_at', 'N/A')}")
        lines.append(f"Balanced: {'✅ Yes' if result.get('balanced') else '❌ No'}")
        lines.append(f"\nTotal Debits: ${result.get('total_debits', 0):.2f}")
        lines.append(f"Total Credits: ${result.get('total_credits', 0):.2f}")
        lines.append("\nAccount Balances:")

        for acc in result.get('accounts', []):
            if acc['balance'] != 0:
                lines.append(f"  {acc['account_code']} - {acc['account_name']}: ${acc['balance']:.2f} {acc['normal_balance']}")

        return "\n".join(lines)

    def _format_entries(self, result: Dict) -> str:
        """Format account entries."""
        lines = []
        lines.append(f"📝 ENTRIES FOR ACCOUNT {result.get('account_code', 'N/A')}")
        lines.append(f"Total Entries: {result.get('entry_count', 0)}")
        lines.append("")

        for entry in result.get('entries', [])[:20]:  # Limit to 20
            lines.append(f"Date: {entry.get('date', 'N/A')}")
            lines.append(f"  Entry ID: {entry.get('entry_id', 'N/A')}")
            if entry.get('debit', 0) > 0:
                lines.append(f"  Debit: ${entry.get('debit', 0):.2f}")
            if entry.get('credit', 0) > 0:
                lines.append(f"  Credit: ${entry.get('credit', 0):.2f}")
            lines.append(f"  Description: {entry.get('description', 'N/A')}")
            lines.append("")

        return "\n".join(lines)

    def _format_suggestions(self, result: Dict) -> str:
        """Format account suggestions."""
        lines = []
        lines.append(f"🔍 Account Suggestions for: {result.get('query', 'N/A')}")
        lines.append("")

        for acc in result.get('suggestions', []):
            lines.append(f"  {acc['code']} - {acc['name']}")
            lines.append(f"    {acc['description']}")

        return "\n".join(lines)

    def _get_help_text(self) -> str:
        """Get help text."""
        return """
📚 ACCOUNTING AGENT HELP

Available commands:

TRANSACTIONS:
  • Post transaction: "Paid $500 for office supplies"
  • Record sale: "Sold goods for $1,200 cash"
  • Record expense: "Rent payment $2,000"

INQUIRIES:
  • Account balance: "Balance for account 1100" or "Cash balance"
  • Trial balance: "Show trial balance"
  • Account entries: "Show entries for account 6000"
  • Find account: "Find rent expense account"

REPORTS:
  • Trial Balance: "Get trial balance report"
  • Account History: "Show history for accounts receivable"

EXAMPLES:
  • "Paid $150 for office supplies from Office Depot"
  • "Received $500 from customer for invoice"
  • "Monthly rent payment $2,500"
  • "Purchased inventory $5,000 on credit"
  • "Salary payment $3,000"
"""
