#!/usr/bin/env python3
"""CLI interface for the accounting agent."""

import sys
import os

# Add my_agent to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'my_agent'))

from my_agent.orchestrator import AccountingOrchestrator
from my_agent.ledger import Ledger
from my_agent.chart_of_accounts import ChartOfAccounts


class AccountingCLI:
    """Command-line interface for accounting agent."""

    def __init__(self):
        self.orchestrator = AccountingOrchestrator()
        self.ledger = Ledger()
        self.coa = ChartOfAccounts()
        self.running = True

    def print_banner(self):
        """Print welcome banner."""
        print("\n" + "=" * 60)
        print("   ACCOUNTING AGENT")
        print("   AI-Powered Double-Entry Bookkeeping")
        print("=" * 60)
        print("\nType 'help' for available commands or enter a transaction.")
        print("Type 'quit' or 'exit' to close.\n")

    def print_help(self):
        """Print help information."""
        help_text = """
📚 AVAILABLE COMMANDS

TRANSACTIONS:
  post <transaction>     - Post a new transaction
  Example: post Paid $500 for office supplies

INQUIRIES:
  balance <account>     - Get account balance
  Example: balance 1100 or balance cash

  trial                  - Show trial balance report
  entries <account>     - Show entries for an account
  Example: entries 1100

ACCOUNT LOOKUP:
  find <keyword>        - Find accounts by keyword
  Example: find rent expense

OTHER:
  help                  - Show this help
  quit / exit           - Exit the program

EXAMPLE TRANSACTIONS:
  • Paid $150 for office supplies from Office Depot
  • Received $500 from customer for invoice #1234
  • Monthly rent payment $2,500
  • Purchased inventory $5,000 on credit from ABC Supplier
  • Salary payment $3,000 for July
  • Sold goods for $1,200 cash
"""
        print(help_text)

    def process_command(self, command: str):
        """Process a user command."""
        command = command.strip()

        if not command:
            return

        # Exit commands
        if command.lower() in ['quit', 'exit', 'q']:
            self.running = False
            print("\n👋 Thank you for using Accounting Agent!")
            return

        # Help command
        if command.lower() == 'help':
            self.print_help()
            return

        # Trial balance
        if command.lower() == 'trial':
            result = self.orchestrator.get_trial_balance()
            print(self._format_trial_balance(result))
            return

        # Post command
        if command.lower().startswith('post '):
            transaction = command[5:].strip()
            result = self.orchestrator.process_transaction(transaction)
            print(self._format_result(result))
            return

        # Balance command
        if command.lower().startswith('balance '):
            account = command[8:].strip()
            # Try as code first
            if account.isdigit():
                result = self.orchestrator.get_account_balance(account)
            else:
                # Search by name
                suggestions = self.coa.get_account_suggestions(account)
                if suggestions:
                    result = self.orchestrator.get_account_balance(suggestions[0]['code'])
                else:
                    result = {'success': False, 'message': f'Account "{account}" not found'}
            print(self._format_balance(result))
            return

        # Entries command
        if command.lower().startswith('entries '):
            account = command[8:].strip()
            if account.isdigit():
                result = self.orchestrator.get_account_entries(account)
            else:
                suggestions = self.coa.get_account_suggestions(account)
                if suggestions:
                    result = self.orchestrator.get_account_entries(suggestions[0]['code'])
                else:
                    result = {'success': False, 'message': f'Account "{account}" not found'}
            print(self._format_entries(result))
            return

        # Find command
        if command.lower().startswith('find '):
            keyword = command[5:].strip()
            suggestions = self.coa.get_account_suggestions(keyword)
            print(self._format_suggestions(keyword, suggestions))
            return

        # Default: process as transaction
        result = self.orchestrator.process_transaction(command)
        print(self._format_result(result))

    def _format_result(self, result):
        """Format transaction result."""
        if result.get('success'):
            lines = ["\n✅ TRANSACTION POSTED SUCCESSFULLY"]
            lines.append(f"Entry ID: {result.get('entry_id', 'N/A')}")

            if 'journal_entry' in result:
                je = result['journal_entry']
                lines.append(f"Date: {je.get('date', 'N/A')}")
                lines.append(f"Description: {je.get('description', 'N/A')}")
                lines.append("\nJournal Entry:")

                for line in je.get('lines', []):
                    if line.get('debit', 0) > 0:
                        lines.append(f"  DEBIT  {line.get('account_code')} {line.get('account_name', '')}: ${line.get('debit', 0):.2f}")
                    if line.get('credit', 0) > 0:
                        lines.append(f"  CREDIT {line.get('account_code')} {line.get('account_name', '')}: ${line.get('credit', 0):.2f}")

            if result.get('balanced') == False:
                lines.append("\n⚠️  Warning: Debits do not equal credits!")

            return "\n".join(lines)
        else:
            return f"\n❌ ERROR: {result.get('message', 'Unknown error')}"

    def _format_balance(self, result):
        """Format balance result."""
        if result.get('success'):
            return f"""
📊 ACCOUNT BALANCE
Account: {result['account_code']} - {result['account_name']}
Normal Balance: {result['normal_balance']}

Total Debits: ${result['debit_total']:.2f}
Total Credits: ${result['credit_total']:.2f}
Net Balance: ${result['balance']:.2f} {result['normal_balance']}
"""
        return f"❌ {result.get('message', 'Error')}"

    def _format_entries(self, result):
        """Format entries result."""
        if result.get('success'):
            lines = [f"\n📝 ENTRIES FOR ACCOUNT {result.get('account_code', 'N/A')}"]
            lines.append(f"Total Entries: {result.get('entry_count', 0)}\n")

            for entry in result.get('entries', [])[:15]:
                lines.append(f"Date: {entry.get('date', 'N/A')}")
                lines.append(f"  Entry: {entry.get('entry_id', 'N/A')}")
                if entry.get('debit', 0) > 0:
                    lines.append(f"  Debit:  ${entry.get('debit', 0):.2f}")
                if entry.get('credit', 0) > 0:
                    lines.append(f"  Credit: ${entry.get('credit', 0):.2f}")
                lines.append(f"  Desc: {entry.get('description', 'N/A')[:60]}")
                lines.append("")

            if result.get('entry_count', 0) > 15:
                lines.append(f"... and {result.get('entry_count', 0) - 15} more entries")

            return "\n".join(lines)
        return f"❌ {result.get('message', 'Error')}"

    def _format_trial_balance(self, result):
        """Format trial balance."""
        lines = ["\n📊 TRIAL BALANCE REPORT"]
        lines.append(f"Generated: {result.get('generated_at', 'N/A')}")
        lines.append(f"Status: {'✅ BALANCED' if result.get('balanced') else '❌ NOT BALANCED'}")
        lines.append(f"\nTotal Debits:  ${result.get('total_debits', 0):,.2f}")
        lines.append(f"Total Credits: ${result.get('total_credits', 0):,.2f}\n")
        lines.append("Account Balances:\n")

        for acc in result.get('accounts', []):
            if acc['balance'] != 0:
                lines.append(f"  {acc['account_code']} - {acc['account_name'][:40]:40} ${acc['balance']:>12.2f} {acc['normal_balance']}")

        return "\n".join(lines)

    def _format_suggestions(self, query, suggestions):
        """Format account suggestions."""
        lines = [f"\n🔍 Account Suggestions: {query}\n"]

        if not suggestions:
            lines.append("  No accounts found.")
        else:
            for acc in suggestions[:10]:
                lines.append(f"  {acc['code']} - {acc['name']}")
                if acc.get('description'):
                    lines.append(f"    {acc['description']}")

        return "\n".join(lines)

    def run(self):
        """Run the CLI."""
        self.print_banner()

        while self.running:
            try:
                command = input("accounting> ").strip()
                if command:
                    self.process_command(command)
            except KeyboardInterrupt:
                print("\n\n👋 Thank you for using Accounting Agent!")
                break
            except Exception as e:
                print(f"\n❌ Error: {str(e)}\n")


def main():
    """Main entry point."""
    cli = AccountingCLI()
    cli.run()


if __name__ == '__main__':
    main()
