# AI Accounting Agent

An intelligent accounting agent that processes natural language transaction input and updates double-entry ledgers automatically.

## Features

- **Natural Language Transaction Entry**: Describe transactions in plain English
- **Double-Entry Bookkeeping**: Automatic debit/credit validation
- **GL Account Coding**: AI-powered account mapping using chart of accounts
- **Transaction Validation**: Ensures accounting accuracy and compliance
- **Trial Balance Reports**: Real-time balance verification
- **Account Inquiries**: Query balances and transaction history

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend Layer                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ Chat Interface│  │Ledger Dashboard│  │Audit Log Viewer│     │
│  └───────┬───────┘  └───────┬───────┘  └───────┬───────┘      │
└──────────┼──────────────────┼──────────────────┼─────────────┘
           │                  │                  │
┌──────────┼──────────────────┼──────────────────┼─────────────┐
│          ▼                  ▼                  ▼              │
│                   Agent Layer (my_agent)                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │Orchestration │  │  Extraction  │  │  GL Coding   │      │
│  │   Agent      │  │   Agent      │  │   Agent      │      │
│  └───────┬───────┘  └───────┬───────┘  └───────┬───────┘      │
│          │                  │                  │              │
│  ┌───────┴───────┐  ┌───────┴───────┐  ┌───────┴───────┐  │
│  │  Validation  │  │ Reconciliation│  │   Reporting   │  │
│  │   Agent      │  │   Agent       │  │   Agent       │  │
│  └──────────────┘  └───────────────┘  └───────────────┘  │
└────────────────────────────┬──────────────────────────────┘
                             │
┌────────────────────────────┼──────────────────────────────┐
│                            ▼                                │
│                      Data Layer                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ SQLite DB    │  │ Chart of     │  │ Transaction  │  │
│  │ (Ledger)     │  │ Accounts     │  │   Log        │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└───────────────────────────────────────────────────────────┘
```

## Project Structure

```
accounting agent/
├── chart_of_accounts.md     # Complete chart of accounts reference
├── cli.py                   # Command-line interface
├── test_agent.py           # Test suite
├── requirements.txt        # Python dependencies
├── my_agent/
│   ├── __init__.py
│   ├── agent.py            # Main agent module
│   ├── ledger.py           # Ledger storage (SQLite)
│   ├── chart_of_accounts.py # Account management
│   ├── agents.py           # Specialized agents
│   └── orchestrator.py     # Workflow orchestration
└── ledger.db               # SQLite database (created on first run)
```

## Installation

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up Google API key:**
   Create `my_agent/.env` with:
   ```
   GOOGLE_API_KEY=your_api_key_here
   GOOGLE_GENAI_USE_VERTEXAI=0
   ```

## Usage

### Web Interface (Recommended)

Start the web server:
```bash
./start_web.sh
# or
python3 web_app.py
```

Then open your browser to: **http://localhost:5000**

The web interface provides:
- 📊 **Journal Entries** - View and filter all journal entries
- 🔍 **Advanced Filters** - Filter by date, account, entry ID, or search text
- 📈 **Trial Balance** - Real-time trial balance report
- 📚 **Chart of Accounts** - Browse all available accounts
- 💰 **Account Balances** - View individual account details

### Interactive CLI

Run the CLI interface:
```bash
python3 cli.py
# or
python3 cli.py
```

### Example Commands

**Post Transactions:**
```
accounting> Paid $500 for office supplies from Office Depot
accounting> Sold goods for $1,200 cash
accounting> Monthly rent payment $2,500
accounting> Purchased inventory $5,000 on credit
```

**Inquire Balances:**
```
accounting> balance 1100
accounting> balance cash
```

**View Reports:**
```
accounting> trial
accounting> entries 1100
```

**Find Accounts:**
```
accounting> find rent expense
accounting> find accounts receivable
```

### Programmatic Usage

```python
from my_agent.orchestrator import AccountingOrchestrator

# Initialize orchestrator
agent = AccountingOrchestrator()

# Process a transaction
result = agent.process_transaction("Paid $150 for office supplies")
print(result)

# Get account balance
balance = agent.get_account_balance("1100")
print(f"Cash balance: ${balance['balance']:.2f}")

# Get trial balance
tb = agent.get_trial_balance()
print(f"Total debits: ${tb['total_debits']:.2f}")
```

## Chart of Accounts

The agent uses a comprehensive chart of accounts covering:

- **Assets (1000-1999)**: Cash, receivables, inventory, fixed assets
- **Liabilities (2000-2999)**: Payables, loans, accrued expenses
- **Equity (3000-3999)**: Capital, retained earnings, reserves
- **Revenue (4000-4999)**: Sales, service income, other income
- **Expenses (5000-8999)**: COGS, operating expenses, finance costs, tax

See `chart_of_accounts.md` for the complete reference.

## Testing

Run the test suite:
```bash
python test_agent.py
```

## How It Works

1. **Transaction Input**: User describes transaction in natural language
2. **Extraction**: Agent extracts structured data (date, amount, accounts)
3. **GL Coding**: Transaction is mapped to proper account codes
4. **Validation**: Double-entry rules are verified
5. **Posting**: Journal entries are recorded in the ledger
6. **Reporting**: Trial balance and account reports are generated

## Agent Components

### Transaction Extraction Agent
Extracts structured data from natural language using NLP.

### GL Coding Agent
Maps transactions to proper GL account codes following double-entry rules.

### Validation Agent
Ensures:
- Debits equal credits
- Account codes are valid
- Amounts are positive
- Dates are properly formatted

### Orchestrator Agent
Coordinates workflows and manages the overall accounting process.

## Database Schema

**journal_entries**
- Entry ID, date, account code, debit, credit, description

**account_balances**
- Account code, debit total, credit total, net balance

**transaction_log**
- Entry ID, action, details, timestamp

## Contributing

This is a demonstration project showing AI agent capabilities in accounting workflows.

## License

MIT License
