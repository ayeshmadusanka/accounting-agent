"""Main accounting agent module."""

from .orchestrator import AccountingOrchestrator
from .ledger import Ledger
from .chart_of_accounts import ChartOfAccounts

# Create the main orchestrator instance
orchestrator = AccountingOrchestrator()

# Export main components
__all__ = ['orchestrator', 'Ledger', 'ChartOfAccounts']
