"""Simplified Chart of Accounts loader and utilities."""

import json
import os
import re
from typing import Dict, List, Optional

# Initially empty chart of accounts - accounts will be created dynamically
# by Gemini AI based on transaction descriptions
SIMPLIFIED_CHART = {}

DEFAULT_CUSTOM_ACCOUNTS_FILE = os.path.join(os.path.dirname(__file__), 'custom_accounts.json')

# Standard accounting number ranges for dynamic account creation
ACCOUNT_TYPE_CONFIG = {
    'asset': {'start': 1000, 'end': 1999, 'normal_balance': 'DR'},
    'liability': {'start': 2000, 'end': 2999, 'normal_balance': 'CR'},
    'equity': {'start': 3000, 'end': 3999, 'normal_balance': 'CR'},
    'revenue': {'start': 4000, 'end': 4999, 'normal_balance': 'CR'},
    'expense': {'start': 5000, 'end': 8999, 'normal_balance': 'DR'}
}


class ChartOfAccounts:
    """Manages the simplified chart of accounts for GL coding."""

    # Shared account caches so all instances in a process see newly created accounts.
    _accounts_cache_by_file: Dict[str, Dict[str, Dict]] = {}

    def __init__(self, accounts_file: str = None):
        """Initialize chart of accounts, including persisted custom accounts."""
        self.accounts_file = accounts_file or DEFAULT_CUSTOM_ACCOUNTS_FILE
        if self.accounts_file not in self._accounts_cache_by_file:
            self._accounts_cache_by_file[self.accounts_file] = self._load_accounts()
        self.accounts = self._accounts_cache_by_file[self.accounts_file]

    def _load_accounts(self) -> Dict[str, Dict]:
        """Load base + persisted custom accounts."""
        accounts = {code: dict(acc) for code, acc in SIMPLIFIED_CHART.items()}
        for custom in self._load_custom_accounts():
            code = str(custom.get('code', '')).strip()
            if not code or code in accounts:
                continue
            accounts[code] = {
                'code': code,
                'name': custom.get('name', 'Custom account'),
                'normal_balance': custom.get('normal_balance', 'DR'),
                'description': custom.get('description', 'Custom account')
            }
        return accounts

    def _load_custom_accounts(self) -> List[Dict]:
        """Read custom accounts from disk."""
        if not os.path.exists(self.accounts_file):
            return []
        try:
            with open(self.accounts_file, 'r', encoding='utf-8') as handle:
                payload = json.load(handle)
            if isinstance(payload, list):
                return [entry for entry in payload if isinstance(entry, dict)]
            return []
        except Exception:
            return []

    def _persist_custom_accounts(self):
        """Persist non-base accounts to disk."""
        custom_accounts = [
            self.accounts[code]
            for code in sorted(self.accounts.keys(), key=lambda x: int(x))
            if code not in SIMPLIFIED_CHART
        ]
        directory = os.path.dirname(self.accounts_file)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(self.accounts_file, 'w', encoding='utf-8') as handle:
            json.dump(custom_accounts, handle, indent=2)

    def _parse_table_row(self, line: str) -> Optional[Dict]:
        """Parse a markdown table row."""
        return None  # Not needed for simplified chart

    def _normalize_name(self, name: str) -> str:
        """Normalize account names for matching."""
        return re.sub(r'\s+', ' ', (name or '')).strip().lower()

    def _canonical_name(self, name: str) -> str:
        """Canonicalized name to prevent near-duplicate account creation."""
        text = self._normalize_name(name)
        text = re.sub(r'[^a-z0-9 ]+', ' ', text)
        tokens = [
            token for token in text.split()
            if token not in {'account', 'accounts', 'expense', 'expenses', 'revenue', 'income', 'payable', 'asset'}
        ]
        singular = []
        for token in tokens:
            if token.endswith('ies') and len(token) > 3:
                singular.append(token[:-3] + 'y')
            elif token.endswith('s') and len(token) > 3:
                singular.append(token[:-1])
            else:
                singular.append(token)
        return ' '.join(singular).strip()

    def _normalize_account_type(self, account_type: str) -> str:
        """Normalize account type input to a known type."""
        value = self._normalize_name(account_type)
        aliases = {
            'assets': 'asset',
            'liabilities': 'liability',
            'equities': 'equity',
            'revenues': 'revenue',
            'income': 'revenue',
            'expenses': 'expense',
            'cost': 'expense',
        }
        value = aliases.get(value, value)
        return value if value in ACCOUNT_TYPE_CONFIG else 'expense'

    def _next_code_for_type(self, account_type: str) -> str:
        """Get next available code for a given account type."""
        config = ACCOUNT_TYPE_CONFIG[self._normalize_account_type(account_type)]
        for code_number in range(config['start'], config['end'] + 1):
            code = str(code_number)
            if code not in self.accounts:
                return code
        raise ValueError(f"No available account code left for type '{account_type}'")

    def _clean_account_name(self, name: str, fallback_type: str) -> str:
        """Produce a readable account name."""
        cleaned = re.sub(r'[^A-Za-z0-9 /&-]+', ' ', name or '')
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        if not cleaned:
            cleaned = f"Auto-created {fallback_type.title()} Account"
        return cleaned[:80]

    def find_account_by_code(self, code: str) -> Optional[Dict]:
        """Find account by exact code."""
        return self.accounts.get(str(code))

    def find_account_by_name_exact(self, account_name: str) -> Optional[Dict]:
        """Find account by normalized exact name."""
        target = self._normalize_name(account_name)
        for acc in self.accounts.values():
            if self._normalize_name(acc.get('name', '')) == target:
                return acc
        return None

    def find_similar_account(self, account_name: str, account_type: str = 'expense') -> Optional[Dict]:
        """Find a near-duplicate account by canonical name within the same type."""
        target = self._canonical_name(account_name)
        if not target:
            return None

        for acc in self.find_accounts_by_type(account_type):
            if self._canonical_name(acc.get('name', '')) == target:
                return acc
        return None

    def find_accounts_by_name(self, name_pattern: str) -> List[Dict]:
        """Find accounts matching name pattern."""
        pattern = self._normalize_name(name_pattern)
        return [
            acc for acc in self.accounts.values()
            if pattern in self._normalize_name(acc.get('name', ''))
            or pattern in self._normalize_name(acc.get('description', ''))
        ]

    def find_accounts_by_type(self, account_type: str) -> List[Dict]:
        """Find all accounts of a specific type (Asset, Liability, etc.)."""
        normalized = self._normalize_account_type(account_type)
        type_mapping = {
            'asset': lambda c: 1000 <= c < 2000,
            'liability': lambda c: 2000 <= c < 3000,
            'equity': lambda c: 3000 <= c < 4000,
            'revenue': lambda c: 4000 <= c < 5000,
            'expense': lambda c: 5000 <= c < 9000
        }

        predicate = type_mapping.get(normalized)
        if not predicate:
            return []

        return [
            acc for acc in self.accounts.values()
            if predicate(int(acc['code']))
        ]

    def create_account(self, name: str, account_type: str = 'expense', description: str = '') -> Dict:
        """Create a new account and persist it for future runs."""
        normalized_type = self._normalize_account_type(account_type)
        existing = self.find_account_by_name_exact(name)
        if existing:
            return existing
        similar = self.find_similar_account(name, normalized_type)
        if similar:
            return similar

        code = self._next_code_for_type(normalized_type)
        config = ACCOUNT_TYPE_CONFIG[normalized_type]
        account = {
            'code': code,
            'name': self._clean_account_name(name, normalized_type),
            'normal_balance': config['normal_balance'],
            'description': (description or f'Auto-created {normalized_type} account').strip()[:160]
        }
        self.accounts[code] = account
        self._persist_custom_accounts()
        return account

    def reset_custom_accounts(self) -> Dict[str, int]:
        """Remove all custom accounts and keep only the base simplified chart."""
        removed_codes = [code for code in list(self.accounts.keys()) if code not in SIMPLIFIED_CHART]
        for code in removed_codes:
            self.accounts.pop(code, None)
        self._persist_custom_accounts()
        return {
            'removed_count': len(removed_codes),
            'remaining_count': len(self.accounts),
        }

    def find_or_create_account(self, name: str, account_type: str = 'expense', description: str = '') -> Dict:
        """Find an account by name or create it if not found."""
        existing = self.find_account_by_name_exact(name)
        if existing:
            return existing
        similar = self.find_similar_account(name, account_type)
        if similar:
            return similar
        return self.create_account(name=name, account_type=account_type, description=description)

    def get_account_suggestions(self, query: str) -> List[Dict]:
        """Get account suggestions based on natural language query.
        With empty chart, returns existing accounts that match the query.
        """
        query_lower = self._normalize_name(query)
        suggestions = []

        # Direct name and description matches from existing dynamically created accounts
        for acc in self.accounts.values():
            if query_lower in self._normalize_name(acc.get('name', '')):
                suggestions.append(acc)
        for acc in self.accounts.values():
            if query_lower in self._normalize_name(acc.get('description', '')) and acc not in suggestions:
                suggestions.append(acc)

        return suggestions[:10]

    def validate_account_code(self, code: str) -> bool:
        """Check if account code exists."""
        return str(code) in self.accounts

    def get_normal_balance(self, code: str) -> str:
        """Get normal balance (DR/CR) for account."""
        acc = self.accounts.get(str(code))
        return acc['normal_balance'] if acc else 'DR'

    def format_account_for_display(self, code: str) -> str:
        """Format account for display."""
        acc = self.accounts.get(str(code))
        if acc:
            return f"{acc['code']} - {acc['name']}"
        return str(code)


# Transaction templates are disabled with empty chart of accounts
# Account creation is now handled dynamically by Gemini AI
TRANSACTION_TEMPLATES = {}


def suggest_accounts_from_description(description: str, coa: ChartOfAccounts) -> Dict[str, List[str]]:
    """Suggest debit and credit account types based on transaction description.
    With empty chart, returns account types rather than specific codes.
    Account creation is handled by Gemini AI in GLCodingAgent.
    """
    desc_lower = (description or '').lower()

    # Determine transaction nature and return account type hints
    # Specific account codes will be created dynamically by Gemini

    # Cash inflow transactions
    if 'sale' in desc_lower and 'cash' in desc_lower:
        return {'hint': 'Cash sale', 'debit_types': ['asset'], 'credit_types': ['revenue']}
    if 'sale' in desc_lower:
        return {'hint': 'Credit sale', 'debit_types': ['asset'], 'credit_types': ['revenue']}
    if any(word in desc_lower for word in ['received', 'receipt', 'collection']):
        return {'hint': 'Cash receipt', 'debit_types': ['asset'], 'credit_types': ['asset']}

    # Cash outflow transactions
    if any(word in desc_lower for word in ['paid', 'payment', 'spent']):
        if any(word in desc_lower for word in ['rent', 'lease']):
            return {'hint': 'Rent payment', 'debit_types': ['expense'], 'credit_types': ['asset']}
        if any(word in desc_lower for word in ['salary', 'wage', 'payroll']):
            return {'hint': 'Salary payment', 'debit_types': ['expense'], 'credit_types': ['asset']}
        if 'supplier' in desc_lower or 'vendor' in desc_lower:
            return {'hint': 'Supplier payment', 'debit_types': ['liability'], 'credit_types': ['asset']}
        return {'hint': 'Cash payment', 'debit_types': ['expense'], 'credit_types': ['asset']}

    # Purchase transactions
    if 'purchase' in desc_lower or 'buy' in desc_lower:
        if 'on credit' in desc_lower or 'on account' in desc_lower:
            return {'hint': 'Credit purchase', 'debit_types': ['expense', 'asset'], 'credit_types': ['liability']}
        return {'hint': 'Cash purchase', 'debit_types': ['expense', 'asset'], 'credit_types': ['asset']}

    # Owner transactions
    if any(word in desc_lower for word in ['owner invest', 'capital contrib', 'contribution']):
        return {'hint': 'Owner investment', 'debit_types': ['asset'], 'credit_types': ['equity']}
    if any(word in desc_lower for word in ['owner withdrew', 'withdrawal', 'drawing']):
        return {'hint': 'Owner withdrawal', 'debit_types': ['equity'], 'credit_types': ['asset']}

    # Loan transactions
    if any(word in desc_lower for word in ['loan received', 'borrowed from']):
        return {'hint': 'Loan received', 'debit_types': ['asset'], 'credit_types': ['liability']}
    if any(word in desc_lower for word in ['loan repayment', 'repaid loan']):
        return {'hint': 'Loan repayment', 'debit_types': ['liability'], 'credit_types': ['asset']}

    # Default: expense paid with cash
    return {
        'hint': 'General transaction',
        'debit_types': ['expense'],
        'credit_types': ['asset']
    }
