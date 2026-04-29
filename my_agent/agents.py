"""Specialized accounting agents for transaction processing."""

import os
from dotenv import load_dotenv
import google.generativeai as genai

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))
google_api_key = os.getenv('GOOGLE_API_KEY')
if google_api_key:
    genai.configure(api_key=google_api_key)
    GEMINI_AVAILABLE = True
else:
    GEMINI_AVAILABLE = False

try:
    from google.adk.agents.llm_agent import Agent
    GOOGLE_API_AVAILABLE = True
except ImportError:
    GOOGLE_API_AVAILABLE = False
    # Create a fallback Agent class
    class Agent:
        def __init__(self, model, name, description, instruction):
            self.model = model
            self.name = name
            self.description = description
            self.instruction = instruction

        def run(self, prompt):
            if GEMINI_AVAILABLE:
                model = genai.GenerativeModel('models/gemini-2.5-flash')
                response = model.generate_content(self.instruction + "\n\n" + prompt)
                return response.text
            return "Fallback response - Google API not available"

from typing import Dict, List, Any, Optional
import json
import re
from datetime import datetime

from .chart_of_accounts import ChartOfAccounts, suggest_accounts_from_description
from .ledger import JournalEntry


def extract_first_json_object(text: str) -> Optional[Dict[str, Any]]:
    """Extract the first decodable JSON object from text."""
    if not text:
        return None

    decoder = json.JSONDecoder()
    for idx, char in enumerate(text):
        if char != '{':
            continue
        try:
            payload, _ = decoder.raw_decode(text[idx:])
            if isinstance(payload, dict):
                return payload
        except json.JSONDecodeError:
            continue
    return None


class TransactionExtractionAgent(Agent):
    """Extracts structured transaction data from natural language text."""

    def __init__(self, model: str = 'gemini-2.0-flash'):
        super().__init__(
            model=model,
            name='transaction_extraction',
            description='Extracts structured transaction data from natural language text input.',
            instruction=self._get_instruction()
        )
        object.__setattr__(self, 'coa', ChartOfAccounts())

    def _get_instruction(self) -> str:
        return """
        You are a Transaction Extraction Agent. Your job is to extract structured accounting transaction data from natural language text.

        When given a transaction description, extract and return:
        1. date: Transaction date (YYYY-MM-DD format)
        2. description: Clear description of the transaction
        3. amount: Transaction amount (numeric)
        4. accounts: List of potential account types involved (asset, liability, equity, revenue, expense)
        5. transaction_type: Type (e.g., "sale", "purchase", "payment", "expense")

        Rules:
        - If no date is specified, use today's date
        - Extract all monetary values mentioned
        - Identify the nature of the transaction from keywords
        - Suggest account types rather than specific codes (accounts are created dynamically)

        Return ONLY valid JSON in this format:
        {
            "date": "2024-01-15",
            "description": "Office supplies purchased from Amazon",
            "amount": 150.00,
            "account_types": {
                "debit": ["expense"],
                "credit": ["liability"]
            },
            "transaction_type": "purchase",
            "confidence": 0.9
        }
        """

    def extract(self, text: str) -> Dict[str, Any]:
        """Extract transaction data from text."""
        if GEMINI_AVAILABLE:
            prompt = f"""
            Extract the transaction details from this text:
            "{text}"

            Return structured JSON with: date, description, amount, accounts (debit/credit lists), transaction_type, and confidence score.
            """
            try:
                model = genai.GenerativeModel('models/gemini-2.5-flash', generation_config={
                    "temperature": 0.3,
                    "top_p": 0.9,
                    "max_output_tokens": 1024,
                })
                response = model.generate_content(self._get_instruction() + "\n\n" + prompt)
                return self._parse_response(response.text)
            except Exception as e:
                print(f"Error calling Gemini: {e}")
                return self._fallback_extraction(text)
        elif GOOGLE_API_AVAILABLE:
            prompt = f"""
            Extract the transaction details from this text:
            "{text}"

            Return structured JSON with: date, description, amount, accounts (debit/credit lists), transaction_type, and confidence score.
            """
            response = self.run(prompt)
            return self._parse_response(response)
        else:
            # Fallback extraction
            return self._fallback_extraction(text)

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """Parse agent response to extract JSON."""
        parsed = extract_first_json_object(response)
        if isinstance(parsed, dict):
            # Convert accounts format to account_types if needed for consistency
            if 'accounts' in parsed and 'account_types' not in parsed:
                parsed['account_types'] = parsed['accounts']
            return parsed

        # Fallback parsing
        return self._fallback_extraction(response)

    def _fallback_extraction(self, text: str) -> Dict[str, Any]:
        """Fallback extraction if LLM response is not valid JSON."""
        import re
        from datetime import datetime

        # Extract amounts
        amounts = re.findall(r'\$?(\d+,?\d*\.?\d*)', text)
        amount = float(amounts[0].replace(',', '')) if amounts else 0.0

        # Extract date
        date_match = re.search(r'(\d{4}-\d{2}-\d{2})', text)
        date = date_match.group(1) if date_match else datetime.now().strftime('%Y-%m-%d')

        # Get account type hints
        suggestions = suggest_accounts_from_description(text, self.coa)

        return {
            'date': date,
            'description': text[:200],
            'amount': amount,
            'account_types': suggestions,
            'transaction_type': 'unknown',
            'confidence': 0.5
        }


class GLCodingAgent(Agent):
    """Maps transactions to General Ledger account codes."""

    def __init__(self, model: str = 'gemini-2.0-flash'):
        super().__init__(
            model=model,
            name='gl_coding',
            description='Maps transactions to proper General Ledger account codes using the chart of accounts.',
            instruction=self._get_instruction()
        )
        object.__setattr__(self, 'coa', ChartOfAccounts())

    def _get_instruction(self) -> str:
        return """
        You are a GL Coding Agent. Your job is to map transaction data to proper General Ledger account codes using the Capital Expenditure (CapEx) Method.

        The chart of accounts is created dynamically. Account types follow standard numbering:
        - 1xxx: Assets (e.g., Cash, Equipment, Vehicles, Buildings, Computers)
        - 2xxx: Liabilities (e.g., Accounts Payable, Bank Loan)
        - 3xxx: Equity (e.g., Owner's Capital)
        - 4xxx: Revenue (e.g., Sales Revenue, Service Revenue)
        - 5xxx-8xxx: Operating Expenses (e.g., Rent, Salaries, Utilities)

        CAPITAL EXPENDITURE (CapEx) METHOD:
        - Capital assets (Equipment, Vehicles, Buildings, Furniture, Computers, Software) are DEBITED to ASSET accounts
        - Capital assets are NOT expensed immediately; they are depreciated over time
        - Only operating expenses (Rent, Salaries, Utilities, Supplies) are expensed immediately

        Double-Entry Rules:
        - Assets & Expenses INCREASE with DEBIT
        - Liabilities, Equity & Revenue INCREASE with CREDIT

        For each transaction, you must:
        1. Identify if the purchase is a capital asset (capitalize) or operating expense (expense)
        2. Identify which accounts are affected (reuse existing or suggest new)
        3. Determine if each account is debited or credited
        4. Ensure debits equal credits
        5. Create appropriate account names based on transaction description

        Return ONLY valid JSON in this format:
        {
            "entry_id": "TXN_20240115_001",
            "date": "2024-01-15",
            "description": "Office equipment purchased on credit from Vendor",
            "lines": [
                {"account_code": "1500", "account_name": "Equipment", "debit": 5000.00, "credit": 0},
                {"account_code": "2000", "account_name": "Accounts payable", "debit": 0, "credit": 5000.00}
            ],
            "explanation": "Debit Equipment (capitalized as asset), Credit Accounts Payable (increases liability)"
        }
        """

    def code_transaction(self, transaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """Code a transaction to GL accounts."""
        if GEMINI_AVAILABLE:
            try:
                decision_entry = self._code_with_gemini_account_decision(transaction_data)
                if not decision_entry.get('error'):
                    return decision_entry
            except Exception as e:
                print(f"Error in Gemini account decision path: {e}")

            prompt = f"""
            Code this transaction to proper GL accounts:

            Transaction Data:
            {json.dumps(transaction_data, indent=2)}

            Apply double-entry bookkeeping rules and return the complete journal entry with debit/credit lines.
            Ensure total debits equal total credits.
            """
            try:
                model = genai.GenerativeModel('models/gemini-2.5-flash', generation_config={
                    "temperature": 0.3,
                    "top_p": 0.9,
                    "max_output_tokens": 1024,
                })
                response = model.generate_content(self._get_instruction() + "\n\n" + prompt)
                return self._parse_coded_entry(response.text)
            except Exception as e:
                print(f"Error calling Gemini: {e}")
                return self._fallback_code_transaction(transaction_data)
        elif GOOGLE_API_AVAILABLE:
            prompt = f"""
            Code this transaction to proper GL accounts:

            Transaction Data:
            {json.dumps(transaction_data, indent=2)}

            Apply double-entry bookkeeping rules and return the complete journal entry with debit/credit lines.
            Ensure total debits equal total credits.
            """
            response = self.run(prompt)
            return self._parse_coded_entry(response)
        else:
            # Fallback coding
            return self._fallback_code_transaction(transaction_data)

    def _code_with_gemini_account_decision(self, transaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """Use Gemini to decide reuse-vs-create account selection."""
        description = (transaction_data.get('description') or '').strip()
        amount = float(transaction_data.get('amount', 0) or 0)
        if not description or amount <= 0:
            return self._create_error_response("Missing transaction description or amount")

        accounts_for_prompt = sorted(
            self.coa.accounts.values(),
            key=lambda acc: int(str(acc.get('code', '0'))),
        )
        accounts_text = "\n".join(
            f"{acc.get('code')} | {acc.get('name')} | {acc.get('normal_balance')} | {acc.get('description', '')}"
            for acc in accounts_for_prompt
        )

        system_prompt = """
You are an accounting assistant selecting GL accounts.
The chart of accounts starts empty - you will create accounts dynamically.
For each side (debit/credit), decide whether to REUSE an existing account or CREATE a new one.

Rules:
1. If the chart is empty, you MUST CREATE new accounts.
2. Reuse an existing account only if it is semantically suitable.
3. If no suitable account exists, choose create with a clear specific account_name.
4. Avoid near-duplicate account names.
5. account_type must be one of: asset, liability, equity, revenue, expense.
6. If cash is paid or received (and not on credit), include a Cash/Bank account on the appropriate side.

Return ONLY JSON:
{
  "transaction": "<short description>",
  "debit": {
    "action": "reuse|create",
    "account_code": "<required when action=reuse>",
    "account_name": "<required when action=create>",
    "account_type": "asset|liability|equity|revenue|expense"
  },
  "credit": {
    "action": "reuse|create",
    "account_code": "<required when action=reuse>",
    "account_name": "<required when action=create>",
    "account_type": "asset|liability|equity|revenue|expense"
  }
}
"""

        prompt = f"""
Transaction:
{json.dumps(transaction_data, indent=2)}

Existing Chart of Accounts:
{accounts_text}
"""

        model = genai.GenerativeModel('models/gemini-2.5-flash', generation_config={
            "temperature": 0.2,
            "top_p": 0.9,
            "max_output_tokens": 1200,
        })
        response = model.generate_content(system_prompt + "\n\n" + prompt)
        decision = extract_first_json_object(getattr(response, 'text', '') or '')
        if not isinstance(decision, dict):
            return self._create_error_response("Gemini decision output was not valid JSON")

        new_account_codes = set()
        debit_account, debit_created = self._resolve_decision_account(
            side='debit',
            side_decision=decision.get('debit', {}),
            description=description,
        )
        if debit_created:
            new_account_codes.add(debit_account['code'])

        credit_account, credit_created = self._resolve_decision_account(
            side='credit',
            side_decision=decision.get('credit', {}),
            description=description,
        )
        if credit_created:
            new_account_codes.add(credit_account['code'])

        entry = {
            'entry_id': f"TXN_{datetime.now().strftime('%Y%m%d')}_001",
            'date': transaction_data.get('date', datetime.now().strftime('%Y-%m-%d')),
            'description': description[:200],
            'lines': [
                {
                    'account_code': debit_account['code'],
                    'account_name': debit_account['name'],
                    'type': 'debit',
                    'debit': amount,
                    'credit': 0,
                    'is_new_account': debit_account['code'] in new_account_codes
                },
                {
                    'account_code': credit_account['code'],
                    'account_name': credit_account['name'],
                    'type': 'credit',
                    'debit': 0,
                    'credit': amount,
                    'is_new_account': credit_account['code'] in new_account_codes
                }
            ],
            'explanation': f"Debit {debit_account['code']}, Credit {credit_account['code']}"
        }

        return self._normalize_coded_entry(entry, fallback_description=description, new_account_codes=new_account_codes)

    def _resolve_decision_account(
        self,
        side: str,
        side_decision: Dict[str, Any],
        description: str,
    ) -> tuple[Dict[str, Any], bool]:
        """Resolve Gemini decision object into a concrete account."""
        side = side if side in {'debit', 'credit'} else 'debit'
        side_decision = side_decision or {}

        action = str(side_decision.get('action', '') or '').strip().lower()
        code = str(side_decision.get('account_code', '') or '').strip()
        name = str(side_decision.get('account_name', '') or '').strip()
        requested_type = str(side_decision.get('account_type', '') or '').strip().lower()

        if action == 'reuse' and code:
            existing = self.coa.find_account_by_code(code)
            if existing:
                return existing, False

        if action == 'reuse' and name:
            existing = self.coa.find_account_by_name_exact(name) or self.coa.find_similar_account(name, requested_type or 'expense')
            if existing:
                return existing, False

        if action == 'create':
            gemini_account = {}
            if not name or not requested_type:
                gemini_account = self._suggest_new_account_with_gemini(description, side)
            preferred_type = requested_type or self._infer_account_type(description, side=side)
            preferred_type = gemini_account.get('account_type', preferred_type) or preferred_type
            create_name = name or self._build_dynamic_account_name(description, preferred_type, side)
            create_name = gemini_account.get('account_name', create_name) or create_name
            return self._get_or_create_account(
                create_name,
                account_type=preferred_type,
                description=f"Auto-created from transaction: {description[:120]}",
            )

        gemini_account = self._suggest_new_account_with_gemini(description, side)
        fallback_type = self._infer_account_type(description, side=side)
        fallback_type = gemini_account.get('account_type', fallback_type) or fallback_type
        fallback_name = name or self._build_dynamic_account_name(description, fallback_type, side)
        fallback_name = gemini_account.get('account_name', fallback_name) or fallback_name
        return self._get_or_create_account(
            fallback_name,
            account_type=fallback_type,
            description=f"Auto-created from transaction: {description[:120]}",
        )

    def _suggest_new_account_with_gemini(self, description: str, side: str) -> Dict[str, str]:
        """Ask Gemini for a suitable new account name/type when account creation is needed."""
        if not GEMINI_AVAILABLE:
            return {}

        try:
            accounts_for_prompt = sorted(
                self.coa.accounts.values(),
                key=lambda acc: int(str(acc.get('code', '0'))),
            )
            accounts_text = "\n".join(
                f"{acc.get('code')} | {acc.get('name')} | {acc.get('normal_balance')}"
                for acc in accounts_for_prompt
            ) if accounts_for_prompt else "(No accounts exist yet - you will create the first accounts)"

            prompt = f"""
You are creating ONE new chart-of-accounts account for a journal entry side.
The chart of accounts may be initially empty - create appropriate accounts as needed.

Transaction description: {description}
Posting side: {side}

Existing accounts:
{accounts_text}

Rules:
1. If the chart is empty, create the first appropriate accounts (e.g., Cash/Bank for asset side)
2. Do not duplicate an existing account.
3. Name must be specific and concise (e.g., "Rent Expense" not "General Expense").
4. account_type must be one of: asset, liability, equity, revenue, expense.
5. Choose a type that matches the posting side and transaction semantics.

Return ONLY JSON:
{{
  "account_name": "string",
  "account_type": "asset|liability|equity|revenue|expense"
}}
"""

            model = genai.GenerativeModel('models/gemini-2.5-flash', generation_config={
                "temperature": 0.2,
                "top_p": 0.9,
                "max_output_tokens": 512,
            })
            response = model.generate_content(prompt)
            parsed = extract_first_json_object(getattr(response, 'text', '') or '')
            if not isinstance(parsed, dict):
                return {}

            account_name = str(parsed.get('account_name', '') or '').strip()
            account_type = str(parsed.get('account_type', '') or '').strip().lower()
            if account_type not in {'asset', 'liability', 'equity', 'revenue', 'expense'}:
                account_type = ''

            if not account_name:
                return {'account_type': account_type} if account_type else {}
            return {
                'account_name': account_name,
                'account_type': account_type,
            }
        except Exception as e:
            print(f"Error generating account suggestion with Gemini: {e}")
            return {}

    def _parse_coded_entry(self, response: str) -> Dict[str, Any]:
        """Parse the coded entry from agent response."""
        parsed = extract_first_json_object(response)
        if not isinstance(parsed, dict):
            return self._create_error_response("Failed to parse response as JSON")

        data = self._normalize_coded_entry(parsed)
        if self._validate_entry(data):
            return data
        return self._create_error_response("Debits and credits do not balance")

    def _validate_entry(self, entry: Dict) -> bool:
        """Validate that debits equal credits."""
        lines = entry.get('lines', [])
        total_debit = sum(line.get('debit', 0) for line in lines)
        total_credit = sum(line.get('credit', 0) for line in lines)
        return abs(total_debit - total_credit) < 0.01

    def _create_error_response(self, error: str) -> Dict:
        """Create an error response."""
        return {
            'error': True,
            'message': error,
            'lines': []
        }

    def _fallback_code_transaction(self, transaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback transaction coding using rule-based logic with dynamic account creation."""
        description = transaction_data.get('description', '')
        amount = float(transaction_data.get('amount', 0) or 0)

        # Get account type hints (returns account types, not codes)
        type_hints = suggest_accounts_from_description(description, self.coa)
        broad_suggestions = self.coa.get_account_suggestions(description)

        # Determine transaction type
        desc_lower = description.lower()
        looks_like_inflow = any(word in desc_lower for word in [
            'received', 'receive', 'sale', 'sold', 'revenue', 'income', 'collection'
        ])
        on_credit = any(phrase in desc_lower for phrase in [
            'on credit', 'on account', 'supplier', 'vendor'
        ])
        new_account_codes = set()

        # Get debit and credit account types from hints
        debit_types = type_hints.get('debit_types', ['expense'])
        credit_types = type_hints.get('credit_types', ['asset'])

        # Select specific types
        debit_type = debit_types[0] if debit_types else 'expense'
        credit_type = credit_types[0] if credit_types else 'asset'

        # Check for existing cash account - create if not exists
        cash_account = self.coa.find_account_by_name_exact('Cash') or self.coa.find_account_by_name_exact('Cash/Bank')
        if not cash_account:
            cash_account, created = self._get_or_create_account(
                'Cash/Bank',
                account_type='asset',
                description='Cash on hand and bank balances'
            )
            if created:
                new_account_codes.add(cash_account['code'])

        # Create or find appropriate accounts based on transaction
        if looks_like_inflow:
            # Revenue transaction
            credit_account, credit_created = self._get_or_create_revenue_account(description, new_account_codes)
            if credit_created:
                new_account_codes.add(credit_account['code'])
            debit_account = cash_account
        else:
            # Expense transaction
            debit_account, debit_created = self._get_or_create_expense_account(description, new_account_codes)
            if debit_created:
                new_account_codes.add(debit_account['code'])

            if on_credit:
                # Create/find accounts payable
                credit_account = self.coa.find_account_by_name_exact('Accounts Payable')
                if not credit_account:
                    credit_account, created = self._get_or_create_account(
                        'Accounts Payable',
                        account_type='liability',
                        description='Amounts owed to suppliers'
                    )
                    if created:
                        new_account_codes.add(credit_account['code'])
            else:
                credit_account = cash_account

        entry = {
            'entry_id': f"TXN_{datetime.now().strftime('%Y%m%d')}_001",
            'date': transaction_data.get('date', datetime.now().strftime('%Y-%m-%d')),
            'description': description[:200],
            'lines': [
                {
                    'account_code': debit_account['code'],
                    'account_name': debit_account['name'],
                    'type': 'debit',
                    'debit': amount,
                    'credit': 0,
                    'is_new_account': debit_account['code'] in new_account_codes
                },
                {
                    'account_code': credit_account['code'],
                    'account_name': credit_account['name'],
                    'type': 'credit',
                    'debit': 0,
                    'credit': amount,
                    'is_new_account': credit_account['code'] in new_account_codes
                }
            ],
            'explanation': f'Debit {debit_account["name"]} (increase), Credit {credit_account["name"]} (increase/decrease)'
        }
        return self._normalize_coded_entry(entry, fallback_description=description, new_account_codes=new_account_codes)

    def _get_or_create_revenue_account(self, description: str, new_account_codes: set) -> tuple[Dict[str, Any], bool]:
        """Get or create a revenue account based on transaction description. Returns (account, created)."""
        desc_lower = description.lower()

        # Check for specific revenue types
        if 'service' in desc_lower:
            return self._get_or_create_account('Service Revenue', 'revenue', 'Revenue from services provided')
        elif 'product' in desc_lower or 'goods' in desc_lower:
            return self._get_or_create_account('Sales Revenue', 'revenue', 'Revenue from product sales')
        elif 'consulting' in desc_lower:
            return self._get_or_create_account('Consulting Revenue', 'revenue', 'Revenue from consulting services')
        elif 'subscription' in desc_lower:
            return self._get_or_create_account('Subscription Revenue', 'revenue', 'Revenue from subscriptions')
        else:
            # Build dynamic account name
            return self._get_or_create_account(
                self._build_dynamic_account_name(description, 'revenue', 'credit'),
                account_type='revenue',
                description=f"Auto-created from transaction: {description[:120]}"
            )

    def _is_capital_expenditure(self, description: str) -> bool:
        """Determine if a purchase should be capitalized as an asset (CapEx Method)."""
        desc_lower = description.lower()

        # Capital assets that should be capitalized
        capital_asset_keywords = [
            'equipment', 'machinery', 'furniture', 'fixture', 'vehicle', 'car', 'truck', 'van',
            'building', 'property', 'land', 'real estate', 'computer', 'laptop', 'desktop',
            'software', 'license', 'patent', 'copyright', 'trademark', 'improvement', 'upgrade',
            'plant', 'machinery', 'tool', 'asset', 'infrastructure', 'hardware'
        ]

        # Check if this is a capital asset purchase
        for keyword in capital_asset_keywords:
            if keyword in desc_lower:
                return True

        return False

    def _get_or_create_capital_asset_account(self, description: str) -> tuple[Dict[str, Any], bool]:
        """Get or create a capital asset account based on transaction description. Returns (account, created)."""
        desc_lower = description.lower()

        # Equipment and machinery
        if 'equipment' in desc_lower or 'machinery' in desc_lower:
            return self._get_or_create_account('Equipment', 'asset', 'Capital equipment and machinery')

        # Furniture and fixtures
        if 'furniture' in desc_lower or 'fixture' in desc_lower:
            return self._get_or_create_account('Furniture and Fixtures', 'asset', 'Office furniture and fixtures')

        # Vehicles
        if 'vehicle' in desc_lower or 'car' in desc_lower or 'truck' in desc_lower or 'van' in desc_lower:
            return self._get_or_create_account('Vehicles', 'asset', 'Motor vehicles and transportation equipment')

        # Buildings and property
        if 'building' in desc_lower or 'property' in desc_lower:
            return self._get_or_create_account('Buildings', 'asset', 'Buildings and improvements')

        # Land
        if 'land' in desc_lower:
            return self._get_or_create_account('Land', 'asset', 'Land and real estate')

        # Computers and hardware
        if 'computer' in desc_lower or 'laptop' in desc_lower or 'desktop' in desc_lower or 'hardware' in desc_lower:
            return self._get_or_create_account('Computer Equipment', 'asset', 'Computers and related hardware')

        # Software and licenses
        if 'software' in desc_lower or 'license' in desc_lower:
            return self._get_or_create_account('Software', 'asset', 'Software and licenses (capitalized)')

        # Intellectual property
        if 'patent' in desc_lower or 'copyright' in desc_lower or 'trademark' in desc_lower:
            return self._get_or_create_account('Intangible Assets', 'asset', 'Patents, copyrights, and trademarks')

        # Build dynamic asset account name
        return self._get_or_create_account(
            self._build_dynamic_account_name(description, 'asset', 'debit'),
            account_type='asset',
            description=f"Capital asset from transaction: {description[:120]}"
        )

    def _get_or_create_expense_account(self, description: str, new_account_codes: set) -> tuple[Dict[str, Any], bool]:
        """Get or create an expense account based on transaction description. Returns (account, created).
        Uses CapEx Method - capital assets are not expensed immediately.
        """
        desc_lower = description.lower()

        # First check if this should be capitalized as an asset (CapEx Method)
        if self._is_capital_expenditure(description):
            return self._get_or_create_capital_asset_account(description)

        # Operating expenses (expensed immediately)
        if 'rent' in desc_lower or 'lease' in desc_lower:
            return self._get_or_create_account('Rent Expense', 'expense', 'Office or facility rent costs')
        elif 'salary' in desc_lower or 'wage' in desc_lower:
            return self._get_or_create_account('Salaries and Wages Expense', 'expense', 'Salary and wage expenses')
        elif 'office supplies' in desc_lower or 'supplies' in desc_lower:
            return self._get_or_create_account('Office Supplies Expense', 'expense', 'Office supplies and consumables')
        elif 'utility' in desc_lower or 'electricity' in desc_lower or 'water' in desc_lower:
            return self._get_or_create_account('Utilities Expense', 'expense', 'Electricity, water, and other utilities')
        elif 'insurance' in desc_lower:
            return self._get_or_create_account('Insurance Expense', 'expense', 'Insurance premiums (expensed)')
        elif 'advertis' in desc_lower or 'marketing' in desc_lower:
            return self._get_or_create_account('Advertising Expense', 'expense', 'Advertising and marketing costs')
        elif 'travel' in desc_lower:
            return self._get_or_create_account('Travel Expense', 'expense', 'Business travel expenses')
        elif 'maintenance' in desc_lower or 'repair' in desc_lower:
            return self._get_or_create_account('Maintenance and Repairs Expense', 'expense', 'Maintenance and repair costs')
        elif 'subscription' in desc_lower and 'software' not in desc_lower:
            return self._get_or_create_account('Subscription Expense', 'expense', 'Subscription expenses')
        else:
            # Build dynamic expense account name
            return self._get_or_create_account(
                self._build_dynamic_account_name(description, 'expense', 'debit'),
                account_type='expense',
                description=f"Operating expense from transaction: {description[:120]}"
            )

    def _normalize_coded_entry(
        self,
        entry: Dict[str, Any],
        fallback_description: str = '',
        new_account_codes: Optional[set] = None
    ) -> Dict[str, Any]:
        """Ensure line accounts are valid and auto-create missing accounts."""
        normalized = dict(entry or {})
        lines = normalized.get('lines', []) or []
        normalized_lines = []
        description = (normalized.get('description') or fallback_description or '').strip()
        new_account_codes = set(new_account_codes or [])

        for line in lines:
            debit = float(line.get('debit', 0) or 0)
            credit = float(line.get('credit', 0) or 0)
            if debit == 0 and credit == 0:
                continue

            side = 'debit' if debit > 0 else 'credit'
            raw_code = str(line.get('account_code', '') or '').strip()
            raw_name = str(line.get('account_name', '') or '').strip()
            account = self.coa.find_account_by_code(raw_code) if raw_code else None
            is_new_account = bool(line.get('is_new_account', False))

            if account is None:
                preferred_type = self._infer_account_type(raw_name or description, side=side)
                fallback_name = raw_name or self._build_dynamic_account_name(description, preferred_type, side)
                account, created = self._get_or_create_account(
                    fallback_name,
                    account_type=preferred_type,
                    description=f"Auto-created from transaction: {description[:120]}"
                )
                if created:
                    new_account_codes.add(account['code'])
                is_new_account = created

            normalized_lines.append({
                'account_code': account['code'],
                'account_name': account['name'],
                'type': side,
                'debit': debit,
                'credit': credit,
                'is_new_account': is_new_account or (account['code'] in new_account_codes)
            })

        normalized_lines = self._apply_cash_rule_and_balance(normalized_lines, description)

        normalized['lines'] = normalized_lines
        if description:
            normalized['description'] = description[:200]
        return normalized

    def _get_or_create_account(self, name: str, account_type: str, description: str) -> tuple[Dict[str, Any], bool]:
        """Return (account, created_flag) while avoiding duplicate creation."""
        existing = self.coa.find_account_by_name_exact(name) or self.coa.find_similar_account(name, account_type)
        if existing:
            return existing, False
        created = self.coa.create_account(name, account_type=account_type, description=description)
        return created, True

    def _is_on_credit(self, description: str) -> bool:
        """Detect credit-term transactions that do not immediately move cash."""
        return any(phrase in description for phrase in ['on credit', 'on account', 'credit terms'])

    def _is_cash_outflow(self, description: str) -> bool:
        """Detect payments/cash-out events."""
        return any(token in description for token in [
            'paid', 'pay ', 'payment', 'spent', 'disbursed', 'settled'
        ])

    def _is_cash_inflow(self, description: str) -> bool:
        """Detect cash-in events."""
        return any(token in description for token in [
            'received', 'receive', 'collected', 'collection', 'cash sale', 'sold for cash'
        ])

    def _apply_cash_rule_and_balance(self, lines: List[Dict[str, Any]], description: str) -> List[Dict[str, Any]]:
        """Apply strict cash rule and keep debits/credits balanced."""
        desc = (description or '').lower()
        if self._is_on_credit(desc):
            return lines

        enforce_outflow = self._is_cash_outflow(desc)
        enforce_inflow = self._is_cash_inflow(desc)
        if not enforce_outflow and not enforce_inflow:
            return lines

        # Find or create the cash account dynamically
        cash_account = self.coa.find_account_by_name_exact('Cash') or self.coa.find_account_by_name_exact('Cash/Bank')
        if not cash_account:
            cash_account, _ = self._get_or_create_account(
                'Cash/Bank',
                account_type='asset',
                description='Cash on hand and bank balances'
            )

        cash_code = cash_account['code']
        cash_name = cash_account['name']

        non_cash_lines = [line for line in lines if str(line.get('account_code')) != cash_code]
        if not non_cash_lines:
            return lines

        total_non_cash_debit = sum(float(line.get('debit', 0) or 0) for line in non_cash_lines)
        total_non_cash_credit = sum(float(line.get('credit', 0) or 0) for line in non_cash_lines)

        cash_debit = 0.0
        cash_credit = 0.0
        if enforce_outflow:
            cash_credit = max(total_non_cash_debit - total_non_cash_credit, 0.0)
            if cash_credit <= 0:
                cash_credit = max(total_non_cash_debit, 0.0)
        elif enforce_inflow:
            cash_debit = max(total_non_cash_credit - total_non_cash_debit, 0.0)
            if cash_debit <= 0:
                cash_debit = max(total_non_cash_credit, 0.0)

        cash_line = {
            'account_code': cash_code,
            'account_name': cash_name,
            'type': 'debit' if cash_debit > 0 else 'credit',
            'debit': cash_debit,
            'credit': cash_credit,
            'is_new_account': False
        }

        adjusted_lines = non_cash_lines + [cash_line]

        # Final balancing adjustment (to cents) on cash line.
        total_debit = round(sum(float(line.get('debit', 0) or 0) for line in adjusted_lines), 2)
        total_credit = round(sum(float(line.get('credit', 0) or 0) for line in adjusted_lines), 2)
        delta = round(total_debit - total_credit, 2)
        if abs(delta) > 0:
            if delta > 0:
                cash_line['credit'] = round(cash_line['credit'] + delta, 2)
                cash_line['type'] = 'credit'
            else:
                cash_line['debit'] = round(cash_line['debit'] + abs(delta), 2)
                cash_line['type'] = 'debit'

        return adjusted_lines

    def _infer_account_type(self, context_text: str, side: str) -> str:
        """Infer account type from text + posting side using CapEx Method."""
        text = (context_text or '').lower()

        if side == 'credit':
            if any(word in text for word in ['sale', 'sold', 'revenue', 'income', 'service']):
                return 'revenue'
            if any(word in text for word in ['loan', 'payable', 'accrued', 'tax', 'due']):
                return 'liability'
            if any(word in text for word in ['capital', 'owner', 'equity', 'investment']):
                return 'equity'
            return 'liability'

        # Debit side - Apply Capital Expenditure (CapEx) Method
        # Capital assets that should be capitalized (debited to asset accounts)
        capital_assets = [
            'equipment', 'machinery', 'furniture', 'fixture', 'vehicle', 'car', 'truck',
            'building', 'property', 'land', 'real estate', 'computer', 'laptop',
            'software', 'license', 'patent', 'copyright', 'improvement', 'upgrade',
            'plant', 'machinery', 'tool', 'asset'
        ]

        if any(word in text for word in capital_assets):
            return 'asset'  # Capitalize as asset per CapEx method

        # Current assets
        if any(word in text for word in ['cash', 'bank', 'petty', 'inventory', 'receivable']):
            return 'asset'

        # Operating expenses (should be expensed immediately)
        operating_expenses = [
            'rent', 'lease', 'salary', 'wage', 'utility', 'electricity', 'water',
            'insurance', 'subscription', 'maintenance', 'repair', 'office supplies',
            'consumables', 'advertising', 'marketing', 'travel', 'entertainment',
            'consulting', 'legal', 'accounting', 'audit', 'fee'
        ]

        if any(word in text for word in operating_expenses):
            return 'expense'

        # COGS
        if any(word in text for word in ['cogs', 'cost of goods', 'cost of sale']):
            return 'expense'

        # Default to expense for operating items
        return 'expense'

    def _build_dynamic_account_name(self, description: str, account_type: str, side: str) -> str:
        """Build a suitable new account name from transaction description."""
        lowered = (description or '').lower()
        if any(term in lowered for term in ['ad', 'ads', 'advertis', 'marketing', 'facebook', 'google ads']):
            return 'Advertising Expense' if account_type == 'expense' else 'Advertising Revenue'
        if 'insurance' in lowered:
            return 'Insurance Expense' if account_type == 'expense' else 'Insurance Revenue'
        if 'vehicle' in lowered or 'car' in lowered:
            return 'Vehicle Expense' if account_type == 'expense' else 'Vehicle Asset'

        cleaned = re.sub(r'(?:[$€£₹]\s*)?\d[\d,]*(?:\.\d+)?', ' ', lowered)
        cleaned = re.sub(r'[^A-Za-z0-9 ]+', ' ', cleaned)
        tokens = [token for token in cleaned.split() if token not in {
            'the', 'a', 'an', 'for', 'from', 'to', 'and', 'of', 'in', 'on',
            'paid', 'pay', 'payment', 'received', 'receive', 'bought',
            'purchased', 'purchase', 'sold', 'sale', 'monthly', 'transaction'
        }]
        core = ' '.join(tokens[:4]).strip()
        if core:
            core = core.title()
        else:
            core = 'General'

        suffix_by_type = {
            'asset': 'Asset',
            'liability': 'Payable',
            'equity': 'Equity',
            'revenue': 'Revenue',
            'expense': 'Expense',
        }
        suffix = suffix_by_type.get(account_type, 'Account')

        if core.lower().endswith(suffix.lower()):
            return core
        return f"{core} {suffix}"


class ValidationAgent(Agent):
    """Validates journal entries for accuracy and compliance."""

    def __init__(self, model: str = 'gemini-2.0-flash'):
        super().__init__(
            model=model,
            name='validation',
            description='Validates journal entries for accounting accuracy and compliance.',
            instruction=self._get_instruction()
        )
        object.__setattr__(self, 'coa', ChartOfAccounts())

    def _get_instruction(self) -> str:
        return """
        You are a Validation Agent. Your job is to validate journal entries for accuracy and compliance.

        Validate:
        1. Debits equal credits (must be within 0.01 tolerance)
        2. Account codes exist in the chart of accounts
        3. Debit/credit direction matches account normal balance
        4. Transaction description is clear and complete
        5. No duplicate entries
        6. Date format is valid (YYYY-MM-DD)
        7. Amounts are positive numbers

        Return ONLY valid JSON in this format:
        {
            "valid": true,
            "errors": [],
            "warnings": [],
            "checks": {
                "debits_equal_credits": true,
                "accounts_exist": true,
                "directions_correct": true,
                "description_complete": true,
                "date_valid": true,
                "amounts_positive": true
            }
        }
        """

    def validate_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        """Validate a journal entry."""
        prompt = f"""
        Validate this journal entry:

        {json.dumps(entry, indent=2)}

        Check all validation rules and return the validation result.
        """

        if GEMINI_AVAILABLE:
            try:
                model = genai.GenerativeModel('models/gemini-2.5-flash', generation_config={
                    "temperature": 0.2,
                    "top_p": 0.9,
                    "max_output_tokens": 1024,
                })
                response = model.generate_content(self._get_instruction() + "\n\n" + prompt)
                return self._parse_validation(response.text, entry)
            except Exception as e:
                print(f"Error calling Gemini: {e}")
                return self._manual_validate(entry)
        elif GOOGLE_API_AVAILABLE:
            response = self.run(prompt)
            return self._parse_validation(response, entry)
        else:
            return self._manual_validate(entry)

    def _parse_validation(self, response: str, entry: Dict) -> Dict[str, Any]:
        """Parse validation response."""
        result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'checks': {}
        }

        try:
            # Try to extract JSON
            json_match = re.search(r'\{[^{}]*"valid".*?\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except Exception:
            pass

        # Manual validation as fallback
        return self._manual_validate(entry)

    def _manual_validate(self, entry: Dict) -> Dict[str, Any]:
        """Manually validate an entry."""
        result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'checks': {}
        }

        lines = entry.get('lines', [])

        # Check debits equal credits
        total_debit = sum(line.get('debit', 0) for line in lines)
        total_credit = sum(line.get('credit', 0) for line in lines)
        result['checks']['debits_equal_credits'] = abs(total_debit - total_credit) < 0.01

        if not result['checks']['debits_equal_credits']:
            result['errors'].append(f"Debits ({total_debit}) != Credits ({total_credit})")

        # Check accounts exist
        result['checks']['accounts_exist'] = True
        for line in lines:
            code = line.get('account_code', '')
            if not self.coa.validate_account_code(code):
                result['checks']['accounts_exist'] = False
                result['errors'].append(f"Invalid account code: {code}")

        # Check amounts positive
        result['checks']['amounts_positive'] = True
        for line in lines:
            if line.get('debit', 0) < 0 or line.get('credit', 0) < 0:
                result['checks']['amounts_positive'] = False
                result['errors'].append("Negative amount found")

        # Check date format
        date = entry.get('date', '')
        result['checks']['date_valid'] = bool(re.match(r'\d{4}-\d{2}-\d{2}', date))
        if not result['checks']['date_valid']:
            result['errors'].append(f"Invalid date format: {date}")

        result['valid'] = len(result['errors']) == 0

        return result


class ReconciliationAgent(Agent):
    """Reconciles transactions against external data sources."""

    def __init__(self, model: str = 'gemini-2.0-flash'):
        super().__init__(
            model=model,
            name='reconciliation',
            description='Reconciles ledger transactions with external data sources like bank statements.',
            instruction=self._get_instruction()
        )

    def _get_instruction(self) -> str:
        return """
        You are a Reconciliation Agent. Your job is to compare ledger transactions with external data sources.

        When given:
        1. Ledger transactions (internal)
        2. External statement data (bank statement, credit card statement, etc.)

        Identify:
        1. Matched transactions (present in both)
        2. Missing transactions (in ledger but not in statement, or vice versa)
        3. Discrepancies (amount differences, date differences)
        4. Unexplained items

        Return ONLY valid JSON in this format:
        {
            "summary": {
                "matched": 10,
                "missing_in_ledger": 2,
                "missing_in_statement": 1,
                "discrepancies": 1
            },
            "matched": [{"ledger_id": "TXN_001", "statement_id": "STMT_001", "amount": 100.00}],
            "missing_in_ledger": [{"statement_id": "STMT_002", "amount": 50.00, "description": "..."}],
            "missing_in_statement": [{"ledger_id": "TXN_003", "amount": 75.00, "description": "..."}],
            "discrepancies": [{"ledger_id": "TXN_004", "statement_id": "STMT_004", "ledger_amount": 100, "statement_amount": 110}]
        }
        """

    def reconcile(self, ledger_transactions: List[Dict], statement_data: List[Dict]) -> Dict[str, Any]:
        """Reconcile ledger with statement data."""
        prompt = f"""
        Reconcile these ledger transactions with the statement data:

        Ledger Transactions:
        {json.dumps(ledger_transactions, indent=2)}

        Statement Data:
        {json.dumps(statement_data, indent=2)}

        Match transactions by amount, date, and description. Identify missing items and discrepancies.
        """

        if GEMINI_AVAILABLE:
            try:
                model = genai.GenerativeModel('models/gemini-2.5-flash', generation_config={
                    "temperature": 0.2,
                    "top_p": 0.9,
                    "max_output_tokens": 2048,
                })
                response = model.generate_content(self._get_instruction() + "\n\n" + prompt)
                return self._parse_reconciliation(response.text)
            except Exception as e:
                print(f"Error calling Gemini: {e}")
                return self._parse_reconciliation("")
        elif GOOGLE_API_AVAILABLE:
            response = self.run(prompt)
            return self._parse_reconciliation(response)
        else:
            return self._parse_reconciliation("")

    def _parse_reconciliation(self, response: str) -> Dict[str, Any]:
        """Parse reconciliation response."""
        try:
            json_match = re.search(r'\{[^{}]*"summary".*?\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except Exception:
            pass

        return {
            'summary': {'matched': 0, 'missing_in_ledger': 0, 'missing_in_statement': 0, 'discrepancies': 0},
            'matched': [],
            'missing_in_ledger': [],
            'missing_in_statement': [],
            'discrepancies': [],
            'error': 'Failed to parse reconciliation response'
        }
