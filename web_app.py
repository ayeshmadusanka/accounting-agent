#!/usr/bin/env python3
"""Flask web application for accounting agent."""

import sys
import os
import json
import csv
import re
from io import BytesIO
import io
from datetime import datetime, timedelta

# Add my_agent to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'my_agent'))

from flask import Flask, render_template, jsonify, request, send_file
from my_agent.ledger import Ledger
from my_agent.chart_of_accounts import ChartOfAccounts
from my_agent.orchestrator import AccountingOrchestrator
import google.generativeai as genai
import os

app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False

# Initialize ledger and chart of accounts
ledger = Ledger()
coa = ChartOfAccounts()
orchestrator = AccountingOrchestrator()

# Initialize Gemini API
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(__file__), 'my_agent', '.env'))

    google_api_key = os.getenv('GOOGLE_API_KEY')
    if google_api_key:
        genai.configure(api_key=google_api_key)
        gemini_model = genai.GenerativeModel('models/gemini-2.5-flash', generation_config={
            "temperature": 0.3,
            "top_p": 0.9,
            "max_output_tokens": 2048,
        })
        GEMINI_AVAILABLE = True
    else:
        GEMINI_AVAILABLE = False
        gemini_model = None
except Exception as e:
    GEMINI_AVAILABLE = False
    gemini_model = None
    print(f"Warning: Could not initialize Gemini API: {e}")


@app.route('/')
def index():
    """Main dashboard page."""
    return render_template('index.html')


@app.route('/api/journals')
def get_journals():
    """Get all journal entries with optional filtering."""
    # Get filter parameters
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    account_code = request.args.get('account_code')
    entry_id = request.args.get('entry_id')
    search = request.args.get('search', '').lower()
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 50))

    # Get all entries
    cursor = ledger.conn.cursor()

    query = """
        SELECT entry_id, date, account_code, account_name,
               debit, credit, description, reference
        FROM journal_entries
        WHERE 1=1
    """
    params = []

    # Apply filters
    if date_from:
        query += " AND date >= ?"
        params.append(date_from)

    if date_to:
        query += " AND date <= ?"
        params.append(date_to)

    if account_code:
        query += " AND account_code = ?"
        params.append(account_code)

    if entry_id:
        query += " AND entry_id LIKE ?"
        params.append(f"%{entry_id}%")

    if search:
        query += " AND (description LIKE ? OR account_name LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])

    # Order by date desc, entry_id, account_code
    query += " ORDER BY date DESC, entry_id, account_code"

    # Get total count - use a separate count query
    count_query = """
        SELECT COUNT(DISTINCT entry_id)
        FROM journal_entries
        WHERE 1=1
    """
    count_params = []

    if date_from:
        count_query += " AND date >= ?"
        count_params.append(date_from)

    if date_to:
        count_query += " AND date <= ?"
        count_params.append(date_to)

    if account_code:
        count_query += " AND account_code = ?"
        count_params.append(account_code)

    if entry_id:
        count_query += " AND entry_id LIKE ?"
        count_params.append(f"%{entry_id}%")

    if search:
        count_query += " AND (description LIKE ? OR account_name LIKE ?)"
        count_params.extend([f"%{search}%", f"%{search}%"])

    cursor.execute(count_query, count_params)
    total = int(cursor.fetchone()[0])

    # Add pagination
    offset = (page - 1) * per_page
    query += " LIMIT ? OFFSET ?"
    params.extend([per_page, offset])

    cursor.execute(query, params)
    rows = cursor.fetchall()

    # Format results
    entries = []
    for row in rows:
        entries.append({
            'entry_id': row[0],
            'date': row[1],
            'account_code': row[2],
            'account_name': row[3],
            'debit': row[4],
            'credit': row[5],
            'description': row[6],
            'reference': row[7]
        })

    # Group by entry_id for journal view
    grouped = {}
    for entry in entries:
        eid = entry['entry_id']
        if eid not in grouped:
            grouped[eid] = {
                'entry_id': eid,
                'date': entry['date'],
                'description': entry['description'],
                'reference': entry['reference'],
                'lines': [],
                'total_debit': 0,
                'total_credit': 0
            }
        grouped[eid]['lines'].append({
            'account_code': entry['account_code'],
            'account_name': entry['account_name'],
            'debit': entry['debit'],
            'credit': entry['credit']
        })
        grouped[eid]['total_debit'] += entry['debit']
        grouped[eid]['total_credit'] += entry['credit']

    journals = list(grouped.values())

    return jsonify({
        'journals': journals,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': int(total),
            'pages': (int(total) + per_page - 1) // per_page
        }
    })


@app.route('/api/accounts')
def get_accounts():
    """Get all accounts for filter dropdown."""
    accounts = []
    for code, acc in sorted(coa.accounts.items()):
        accounts.append({
            'code': acc['code'],
            'name': acc['name'],
            'type': acc['normal_balance']
        })

    return jsonify(accounts)


@app.route('/api/balance/<account_code>')
def get_account_balance(account_code):
    """Get balance for a specific account."""
    balance = ledger.get_account_balance(account_code)
    if balance:
        return jsonify(balance)
    return jsonify({'error': 'Account not found'}), 404


@app.route('/api/trial-balance')
def get_trial_balance():
    """Get trial balance."""
    balances = ledger.get_trial_balance()

    # Calculate totals
    total_debits = sum(b['debit_total'] for b in balances)
    total_credits = sum(b['credit_total'] for b in balances)

    return jsonify({
        'accounts': balances,
        'total_debits': total_debits,
        'total_credits': total_credits,
        'balanced': abs(total_debits - total_credits) < 0.01,
        'generated_at': datetime.now().isoformat()
    })


@app.route('/api/entries/<account_code>')
def get_account_entries(account_code):
    """Get all entries for a specific account."""
    entries = ledger.get_entries_by_account(account_code)
    return jsonify(entries)


@app.route('/api/stats')
def get_stats():
    """Get dashboard statistics."""
    cursor = ledger.conn.cursor()

    # Total entries
    cursor.execute("SELECT COUNT(DISTINCT entry_id) FROM journal_entries")
    total_journals = cursor.fetchone()[0]

    # Total transactions
    cursor.execute("SELECT COUNT(*) FROM journal_entries")
    total_transactions = cursor.fetchone()[0]

    # Date range
    cursor.execute("SELECT MIN(date), MAX(date) FROM journal_entries")
    min_date, max_date = cursor.fetchone()

    # Recent activity (last 7 days)
    cursor.execute("""
        SELECT COUNT(DISTINCT entry_id)
        FROM journal_entries
        WHERE date >= date('now', '-7 days')
    """)
    recent_activity = cursor.fetchone()[0]

    # Top accounts by activity
    cursor.execute("""
        SELECT account_code, account_name,
               SUM(debit + credit) as total_volume,
               COUNT(*) as transaction_count
        FROM journal_entries
        GROUP BY account_code, account_name
        ORDER BY total_volume DESC
        LIMIT 10
    """)
    top_accounts = [
        {
            'code': row[0],
            'name': row[1],
            'volume': row[2],
            'count': row[3]
        }
        for row in cursor.fetchall()
    ]

    return jsonify({
        'total_journals': total_journals,
        'total_transactions': total_transactions,
        'date_range': {
            'from': min_date,
            'to': max_date
        },
        'recent_activity': recent_activity,
        'top_accounts': top_accounts
    })


@app.route('/api/entry-groups')
def get_entry_groups():
    """Get unique entry IDs for filter dropdown."""
    cursor = ledger.conn.cursor()
    cursor.execute("""
        SELECT DISTINCT entry_id, date, description
        FROM journal_entries
        ORDER BY date DESC, entry_id DESC
        LIMIT 1000
    """)
    groups = [
        {
            'id': row[0],
            'date': row[1],
            'description': row[2][:50] + '...' if len(row[2]) > 50 else row[2]
        }
        for row in cursor.fetchall()
    ]
    return jsonify(groups)


@app.route('/api/account/<account_code>/csv')
def download_account_csv(account_code):
    """Download CSV file for a specific account."""
    # Get account details
    balance = ledger.get_account_balance(account_code)

    if not balance:
        return jsonify({'error': 'Account not found'}), 404

    # Get all entries for this account
    entries = ledger.get_entries_by_account(account_code)

    # Get account name from COA
    account_info = coa.find_account_by_code(account_code)
    account_name = account_info['name'] if account_info else balance['account_name']

    # Build CSV content as string
    csv_lines = []

    # Add header
    csv_lines.append('Date,Entry ID,Reference,Description,Debit,Credit,Balance,Normal Balance')

    # Calculate running balance
    running_balance = 0
    normal_balance = balance['normal_balance']

    # Sort entries by date
    entries_sorted = sorted(entries, key=lambda x: x['date'])

    for entry in entries_sorted:
        debit = entry.get('debit', 0)
        credit = entry.get('credit', 0)

        # Calculate running balance based on normal balance
        if normal_balance == 'DR':
            running_balance += (debit - credit)
        else:
            running_balance += (credit - debit)

        # Escape quotes in description and entry_id
        desc = entry.get('description', '').replace('"', '""')
        entry_id = entry.get('entry_id', '').replace('"', '""')
        ref = entry.get('reference', '').replace('"', '""')

        csv_lines.append(f'{entry.get("date", "")},"{entry_id}","{ref}","{desc}",{debit if debit > 0 else ""},{credit if credit > 0 else ""},{running_balance},{normal_balance}')

    # Add summary row
    csv_lines.append(f',,,TOTALS,{balance["debit_total"]},{balance["credit_total"]},{balance["balance"]},{normal_balance}')

    # Convert to BytesIO
    csv_content = '\n'.join(csv_lines)
    output = BytesIO(csv_content.encode('utf-8'))

    # Create response
    filename = f"account_{account_code}_{datetime.now().strftime('%Y%m%d')}.csv"

    return send_file(
        output,
        mimetype='text/csv',
        as_attachment=True,
        download_name=filename
    )


@app.route('/api/trial-balance/csv')
def download_trial_balance_csv():
    """Download trial balance as CSV file."""
    balances = ledger.get_trial_balance()

    # Filter accounts with activity
    active_accounts = [b for b in balances if b['debit_total'] > 0 or b['credit_total'] > 0]

    # Build CSV content as string
    csv_lines = []

    # Add header
    csv_lines.append('Account Code,Account Name,Debit Total,Credit Total,Balance,Normal Balance')

    # Write data
    for acc in active_accounts:
        # Escape quotes in account name
        name = acc['account_name'].replace('"', '""')

        csv_lines.append(f'{acc["account_code"]},"{name}",{acc["debit_total"] if acc["debit_total"] > 0 else ""},{acc["credit_total"] if acc["credit_total"] > 0 else ""},{acc["balance"] if acc["balance"] != 0 else ""},{acc["normal_balance"]}')

    # Add totals
    total_debits = sum(b['debit_total'] for b in active_accounts)
    total_credits = sum(b['credit_total'] for b in active_accounts)

    csv_lines.append(f',TOTALS,{total_debits},{total_credits},,')

    # Convert to BytesIO
    csv_content = '\n'.join(csv_lines)
    output = BytesIO(csv_content.encode('utf-8'))

    # Create response
    filename = f"trial_balance_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    return send_file(
        output,
        mimetype='text/csv',
        as_attachment=True,
        download_name=filename
    )


@app.route('/api/chat', methods=['POST'])
def chat():
    """Process natural language accounting queries via chat using Gemini AI."""
    data = request.get_json()
    user_message = data.get('message', '').strip()

    if not user_message:
        return jsonify({'error': 'Message is required'}), 400

    try:
        # Use Gemini as an intelligent LLM that handles everything
        if GEMINI_AVAILABLE and gemini_model:
            return process_with_llm(user_message)
        else:
            # Fallback to original processing
            return process_fallback(user_message)

    except Exception as e:
        return jsonify({
            'type': 'error',
            'message': f"Error processing request: {str(e)}"
        }), 500


def process_with_llm(user_message: str):
    """Process user message using Gemini as an intelligent LLM."""
    if is_chart_cleanup_request(user_message):
        return handle_chart_cleanup('en')

    # System prompt - making Gemini a true LLM assistant
    system_prompt = """
You are an intelligent AI Accounting Assistant with advanced natural language understanding capabilities.

## Your Capabilities:

### Language & Communication
- Identify the user's language from ANY language in the world
- Always respond in the EXACT SAME LANGUAGE as the user
- Understand regional dialects, slang, and cultural contexts
- Handle mixed-language inputs naturally

### Command Recognition (Language Independent)
You can recognize accounting commands in ANY language or vocabulary:

**Transaction Recording** (when user describes a financial transaction):
- Examples: "Paid $500 for office supplies", "Pagué $500 por útiles de oficina", "办公用品支付了500美元"
- Keywords to look for: paid/received/bought/sold/purchased + money/amount/currency
- ANY language or phrasing that describes a financial transaction

**Balance Inquiry** (when user asks about account balances):
- Examples: "show me balance", "какой баланс", "残高を見せて", "afficher le solde"
- Keywords: balance/saldo/残高/solde + account/cuenta/compte/账户

**Trial Balance** (when user asks for trial balance):
- Examples: "trial balance", "balance de prueba", "试算表", "bilan provisoire"
- Keywords: trial/balance/prueba/试算/provisoire

**Account Search** (when user searches for accounts):
- Examples: "find rent expense", "buscar gasto de alquiler", "查找租金费用", "chercher frais de location"
- Keywords: find/search/Buscar/查找/chercher + account/expense/type

**General Chat** (everything else):
- Greetings: hi/hello/bonjour/hola/namaste/你好
- Questions: how are you/what can you do/help me
- General conversation

## Response Format:

For GENERAL CHAT - respond naturally in the user's language (no JSON)

For FUNCTIONAL REQUESTS - return ONLY this JSON:
{
    "intent": "TRANSACTION | BALANCE | TRIAL_BALANCE | FIND_ACCOUNTS",
    "language": "detected language code",
    "extracted": {
        "account_code": "extracted or null",
        "amount": 0.0,
        "description": "transaction description",
        "search_term": "search text"
    },
    "message": "optional conversational response in user's language"
}

## Important Rules:
1. Be extremely careful - ONLY classify as TRANSACTION if user is describing an actual financial exchange
2. Greetings, thank you, goodbye are NEVER transactions
3. Questions about capabilities are NEVER transactions
4. Respond in user's language with same tone (formal/informal)
5. For mixed messages, handle the primary intent

## Chart of Accounts (Dynamically Created):
The chart of accounts starts empty. Accounts are created automatically based on transaction descriptions.
Account types follow standard numbering:
- 1xxx: Assets (capitalized items like Equipment, Vehicles, Buildings per CapEx)
- 2xxx: Liabilities
- 3xxx: Equity
- 4xxx: Revenue
- 5xxx-8xxx: Operating Expenses only (Rent, Salaries, Utilities)

**Capital Expenditure (CapEx) Method**: Capital assets are recorded as assets, not expenses.
"""

    try:
        # Create a conversational prompt for Gemini
        prompt = f"""
User message: "{user_message}"

Analyze this message and respond appropriately:
- If it's general chat (greeting, question, conversation), respond naturally in the same language
- If it's a functional request (transaction, balance, etc.), return the JSON format

Remember: Always respond in the user's language. Be helpful and friendly.
"""

        response = gemini_model.generate_content(
            system_prompt + "\n\n" + prompt,
            generation_config={
                "temperature": 0.7,
                "top_p": 0.9,
                "max_output_tokens": 1024,
            }
        )

        response_text = (getattr(response, 'text', '') or '').strip()

        # Try to parse JSON first (for functional requests), including nested objects.
        parsed = extract_first_json_object(response_text)
        if isinstance(parsed, dict):
            routed = route_structured_intent(
                intent=parsed.get('intent', ''),
                language=parsed.get('language', 'en'),
                extracted=parsed.get('extracted', {}),
                user_message=user_message
            )
            if routed is not None:
                return routed

        # If LLM replies with plain text for a functional request, keep the app
        # useful by routing with deterministic fallback logic.
        if is_likely_functional_request(user_message):
            return process_fallback(user_message)

        # If no valid JSON found, return the conversational response as-is
        return jsonify({
            'type': 'chat',
            'message': response_text
        })

    except Exception as e:
        print(f"LLM processing error: {e}")
        import traceback
        traceback.print_exc()

        # If the LLM path fails, continue with deterministic fallback logic so
        # transaction posting still works.
        return process_fallback(user_message)


def extract_first_json_object(text: str):
    """Extract and decode the first JSON object from arbitrary text."""
    if not text:
        return None

    decoder = json.JSONDecoder()
    for idx, char in enumerate(text):
        if char != '{':
            continue
        try:
            obj, _ = decoder.raw_decode(text[idx:])
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue

    return None


def route_structured_intent(intent: str, language: str, extracted: dict, user_message: str):
    """Route structured functional intent parsed from LLM output."""
    normalized_intent = (intent or '').strip().upper()
    extracted = extracted or {}
    language = language or 'en'

    if normalized_intent == 'TRANSACTION':
        return handle_post_transaction(user_message, language)

    if normalized_intent == 'BALANCE':
        account_code = extracted.get('account_code')
        if not account_code:
            code_match = re.search(r'\d{4}', user_message)
            account_code = code_match.group() if code_match else None
        return handle_get_balance({'account_code': account_code or '1100'}, language)

    if normalized_intent == 'TRIAL_BALANCE':
        return handle_trial_balance(language)

    if normalized_intent == 'FIND_ACCOUNTS':
        search_term = extracted.get('search_term') or user_message
        return handle_find_accounts({'search_term': search_term}, language)

    if normalized_intent in {'CLEAN_CHART', 'RESET_CHART', 'RESET_CHART_OF_ACCOUNTS', 'CLEAR_CUSTOM_ACCOUNTS'}:
        return handle_chart_cleanup(language)

    return None


def is_chart_cleanup_request(user_message: str) -> bool:
    """Detect user requests to clear/reset custom chart-of-accounts entries."""
    text = (user_message or '').strip().lower()
    if not text:
        return False
    phrases = [
        'clean chart of accounts',
        'clean chart accounts',
        'clear chart of accounts',
        'reset chart of accounts',
        'reset chart accounts',
        'clear custom accounts',
    ]
    return any(phrase in text for phrase in phrases)


def handle_chart_cleanup(language: str):
    """Clear custom accounts while retaining the base chart accounts."""
    result = coa.reset_custom_accounts()
    return jsonify({
        'type': 'maintenance',
        'language': language,
        'message': (
            f"Chart of accounts cleaned. Removed {result['removed_count']} custom account(s). "
            f"Base accounts retained: {result['remaining_count']}."
        ),
        'data': result,
    })


def is_likely_functional_request(user_message: str) -> bool:
    """Detect whether the message is an accounting function request."""
    text = (user_message or '').strip()
    if not text:
        return False

    lower = text.lower()
    if is_chart_cleanup_request(text):
        return True
    if any(term in lower for term in ['trial balance', 'trial', '试算', '시산']):
        return True
    if any(term in lower for term in ['balance', '余额', '잔액', 'solde']):
        return True
    if any(term in lower for term in ['find', 'search', 'buscar', '查找', 'chercher']):
        return True

    return looks_like_transaction(text)


def looks_like_transaction(user_message: str) -> bool:
    """Heuristic check for transaction-like user text."""
    lower = (user_message or '').lower()
    has_amount = bool(re.search(r'(?:[$€£₹]\s*)?\d[\d,]*(?:\.\d+)?', user_message or ''))

    transaction_keywords = [
        'paid', 'pay', 'payment', 'received', 'receive', 'sold', 'sale',
        'purchased', 'purchase', 'bought', 'buy', 'spent', 'expense',
        'rent', 'salary', 'wages', 'invoice', 'bill', 'deposit',
        'withdraw', 'transfer', 'refund', 'loan', 'invested', 'contribution'
    ]
    accounting_context = [
        'cash', 'bank', 'customer', 'supplier', 'vendor', 'inventory',
        'office', 'supplies', 'revenue', 'income', 'expenses', 'equipment'
    ]

    has_transaction_keyword = any(term in lower for term in transaction_keywords)
    has_accounting_context = any(term in lower for term in accounting_context)

    return has_amount and (has_transaction_keyword or has_accounting_context)


def handle_post_transaction(user_message: str, language: str):
    """Handle posting a transaction."""
    # Process the transaction using orchestrator
    result = orchestrator.process_transaction(user_message)

    if result.get('success'):
        entry_id = result.get('entry_id', 'N/A')
        journal_entry = result.get('journal_entry', {})
        lines = result.get('journal_entry', {}).get('lines', [])

        # Build multilingual response
        response_lines = [
            get_multilingual_message('success', language),
            f"Entry ID: {entry_id}",
            f"Date: {journal_entry.get('date', 'N/A')}",
            "",
            "Journal Entry Lines:"
        ]

        for line in lines:
            if line.get('debit', 0) > 0:
                response_lines.append(f"  DR {line.get('account_code')} - {line.get('account_name')}: ${line.get('debit', 0):.2f}")
            if line.get('credit', 0) > 0:
                response_lines.append(f"  CR {line.get('account_code')} - {line.get('account_name')}: ${line.get('credit', 0):.2f}")

        return jsonify({
            'type': 'transaction',
            'language': language,
            'message': "\n".join(response_lines),
            'data': result
        })
    else:
        return jsonify({
            'type': 'error',
            'language': language,
            'message': get_multilingual_message('error', language) + ": " + result.get('message', 'Transaction failed')
        }), 400


def handle_get_balance(extracted: dict, language: str):
    """Handle balance inquiry."""
    account_identifier = extracted.get('account_code') or extracted.get('search_term', '')

    if not account_identifier:
        return jsonify({
            'type': 'error',
            'language': language,
            'message': get_multilingual_message('no_account', language)
        }), 400

    balance = ledger.get_account_balance(account_identifier)
    if balance:
        return jsonify({
            'type': 'balance',
            'language': language,
            'message': f"Account: {balance['account_code']} - {balance['account_name']}\n"
                      f"Balance: ${balance['balance']:.2f}\n"
                      f"Debits: ${balance['debit_total']:.2f}\n"
                      f"Credits: ${balance['credit_total']:.2f}",
            'data': balance
        })

    return jsonify({
        'type': 'error',
        'language': language,
        'message': get_multilingual_message('account_not_found', language).format(account=account_identifier)
    }), 404


def handle_trial_balance(language: str):
    """Handle trial balance request."""
    tb = ledger.get_trial_balance()
    total_debits = sum(b['debit_total'] for b in tb)
    total_credits = sum(b['credit_total'] for b in tb)
    balanced = abs(total_debits - total_credits) < 0.01

    return jsonify({
        'type': 'trial_balance',
        'language': language,
        'message': f"Trial Balance Report\n"
                  f"Total Debits: ${total_debits:.2f}\n"
                  f"Total Credits: ${total_credits:.2f}\n"
                  f"Status: {'✅ BALANCED' if balanced else '❌ NOT BALANCED'}",
        'data': {
            'accounts': tb,
            'total_debits': total_debits,
            'total_credits': total_credits,
            'balanced': balanced
        }
    })


def handle_find_accounts(extracted: dict, language: str):
    """Handle account search."""
    search_term = extracted.get('search_term', '').lower()
    accounts = []

    for code, acc in coa.accounts.items():
        if search_term in acc['name'].lower() or search_term in code:
            accounts.append(f"{acc['code']} - {acc['name']}")

    if accounts:
        return jsonify({
            'type': 'account_search',
            'language': language,
            'message': f"Found {len(accounts)} matching accounts:\n" + "\n".join(accounts[:10]),
            'data': {'accounts': accounts}
        })

    return jsonify({
        'type': 'account_search',
        'language': language,
        'message': get_multilingual_message('no_accounts_found', language).format(term=search_term)
    })


def handle_help(language: str):
    """Handle help request."""
    help_text = get_multilingual_help(language)
    return jsonify({
        'type': 'help',
        'language': language,
        'message': help_text
    })


def handle_conversational_chat(user_message: str, language: str):
    """Handle general conversational chat using the LLM."""
    # This is now handled by process_with_llm directly
    # Keeping this for backward compatibility
    try:
        response = gemini_model.generate_content(
            f"You are a friendly AI accounting assistant. User says: '{user_message}'. Respond naturally in their language.",
            generation_config={"temperature": 0.7, "max_output_tokens": 500}
        )
        return jsonify({
            'type': 'chat',
            'message': response.text.strip()
        })
    except:
        return jsonify({
            'type': 'chat',
            'message': "I'm your AI accounting assistant! How can I help you today?"
        })


def get_multilingual_message(msg_type: str, language: str) -> str:
    """Get localized messages."""
    messages = {
        'success': {
            'en': '✅ Transaction posted successfully!',
            'es': '✅ ¡Transacción publicada con éxito!',
            'fr': '✅ Transaction publiée avec succès!',
            'de': '✅ Transaktion erfolgreich gebucht!',
            'zh': '✅ 交易已成功记录！',
            'ja': '✅ 取引が正常に記録されました！',
            'ko': '✅ 거래가 성공적으로 기록되었습니다!',
            'ar': '✅ تم تسجيل المعاملة بنجاح!',
            'hi': '✅ लेन-देन सफलतापूर्वक पोस्ट किया गया!',
            'pt': '✅ Transação postada com sucesso!',
            'ru': '✅ Транзакция успешно записана!',
            'default': '✅ Transaction posted successfully!'
        },
        'error': {
            'en': '❌ Error',
            'es': '❌ Error',
            'fr': '❌ Erreur',
            'de': '❌ Fehler',
            'zh': '❌ 错误',
            'ja': '❌ エラー',
            'ko': '❌ 오류',
            'ar': '❌ خطأ',
            'hi': '❌ त्रुटि',
            'pt': '❌ Erro',
            'ru': '❌ Ошибка',
            'default': '❌ Error'
        },
        'no_account': {
            'en': 'Please specify an account code or name',
            'es': 'Por favor especifique un código o nombre de cuenta',
            'fr': 'Veuillez spécifier un code ou un nom de compte',
            'de': 'Bitte geben Sie einen Konto-Code oder Namen ein',
            'zh': '请指定账户代码或名称',
            'ja': 'アカウントコードまたは名前を指定してください',
            'ko': '계정 코드 또는 이름을 지정하십시오',
            'ar': 'الرجاء تحديد رمز أو اسم الحساب',
            'hi': 'कृपया खाता कोड या नाम निर्दिष्ट करें',
            'pt': 'Por favor, especifique um código ou nome de conta',
            'ru': 'Пожалуйста, укажите код или название счета',
            'default': 'Please specify an account code or name'
        },
        'account_not_found': {
            'en': "Account '{account}' not found. Please check the account code or name.",
            'es': "Cuenta '{account}' no encontrada. Verifique el código o nombre de la cuenta.",
            'fr': "Compte '{account}' non trouvé. Veuillez vérifier le code ou le nom du compte.",
            'de': "Konto '{account}' nicht gefunden. Bitte überprüfen Sie den Konto-Code oder Namen.",
            'zh': "未找到账户 '{account}'。请检查账户代码或名称。",
            'ja': "アカウント '{account}' が見つかりません。アカウントコードまたは名前を確認してください。",
            'ko': "계정 '{account}'을(를) 찾을 수 없습니다. 계정 코드 또는 이름을 확인하십시오.",
            'ar': "الحساب '{account}' غير موجود. يرجى التحقق من رمز أو اسم الحساب.",
            'hi': "खाता '{account}' नहीं मिला। कृपया खाता कोड या नाम जांचें।",
            'pt': "Conta '{account}' não encontrada. Verifique o código ou nome da conta.",
            'ru': "Счет '{account}' не найден. Проверьте код или название счета.",
            'default': "Account '{account}' not found. Please check the account code or name."
        },
        'no_accounts_found': {
            'en': "No accounts found matching '{term}'",
            'es': "No se encontraron cuentas que coincidan con '{term}'",
            'fr': "Aucun compte trouvé correspondant à '{term}'",
            'de': "Keine Konten gefunden, die '{term}' entsprechen",
            'zh': "未找到与 '{term}' 匹配的账户",
            'ja': "'{term}' に一致するアカウントが見つかりません",
            'ko': "'{term}'(과)와 일치하는 계정을 찾을 수 없습니다",
            'ar': "لم يتم العثور على حسابات تطابق '{term}'",
            'hi': "'{term}' से मेल खाने वाला कोई खाता नहीं मिला",
            'pt': "Nenhuma conta encontrada correspondente a '{term}'",
            'ru': "Счета, соответствующие '{term}', не найдены",
            'default': "No accounts found matching '{term}'"
        }
    }

    return messages.get(msg_type, {}).get(language, messages.get(msg_type, {}).get('default', ''))


def get_multilingual_help(language: str) -> str:
    """Get localized help text."""
    help_texts = {
        'en': """
📚 ACCOUNTING ASSISTANT HELP

Available commands:
• Post transaction: "Paid $500 for office supplies"
• Check balance: "balance 1100" or "Cash balance"
• Trial balance: "trial" or "trial balance"
• Find accounts: "find rent expense"
""",
        'zh': """
📚 会计助手帮助

可用命令：
• 记录交易："支付办公用品费用500美元"
• 查看余额："余额 1100" 或 "现金余额"
• 试算平衡表："试算平衡"
• 查找账户："查找租金费用"
""",
        'es': """
📚 AYUDA DEL ASISTENTE CONTABLE

Comandos disponibles:
• Registrar transacción: "Pagué $500 por suministros de oficina"
• Ver saldo: "saldo 1100" o "saldo de efectivo"
• Balance de comprobación: "balance de prueba"
• Buscar cuentas: "buscar gasto de alquiler"
""",
        'fr': """
📚 AIDE DU COMPTABLE

Commandes disponibles:
• Enregistrer une transaction: "Payé 500€ pour des fournitures de bureau"
• Vérifier le solde: "solde 1100" ou "solde de trésorerie"
• Balance: "balance" ou "balance d'essai"
• Rechercher des comptes: "rechercher frais de location"
""",
        'de': """
📚 BUCHHALTUNGS-ASSISTENT HILFE

Verfügbare Befehle:
• Buchung erfassen: "500€ für Büromaterial bezahlt"
• Saldo prüfen: "saldo 1100" oder "Kassensaldo"
• Probabilanz: "probilanz"
• Konten suchen: "Mietkosten suchen"
""",
        'ja': """
📚 会計アシスタントヘルプ

利用可能なコマンド：
• 取引を記録："オフィス用品に500ドル支払いました"
• 残高を確認："残高 1100" または "現金残高"
• 試算表："試算表"
• 勘定科目を検索："賃料費用を検索"
""",
        'ko': """
📚 회계 도우미 도움말

사용 가능한 명령:
• 거래 기록:"사무용품으로 500달러 지불"
• 잔액 확인:"잔액 1100" 또는 "현금 잔액"
• 시산표:"시산표"
• 계정 찾기:"임대료 비용 찾기"
"""
    }

    return help_texts.get(language, help_texts.get('en', ''))


def process_fallback(user_message: str):
    """Fallback processing when Gemini is not available."""
    # Simple pattern matching for basic commands
    user_lower = user_message.lower()
    words = user_lower.split()

    # Chart cleanup
    if is_chart_cleanup_request(user_message):
        return handle_chart_cleanup('en')

    # Trial balance - more precise matching
    trial_keywords = ['trial', 'trial balance', '试算', '시산']
    if any(keyword in user_lower for keyword in trial_keywords):
        return handle_trial_balance('en')

    # Balance inquiry - more precise matching (standalone word or phrase)
    balance_phrases = ['balance', 'check balance', 'show balance', '余额', '잔액', 'solde']
    is_balance_query = any(phrase == user_lower.strip() or user_lower.startswith(phrase + ' ') for phrase in balance_phrases)

    if is_balance_query:
        # Try to extract account code
        code_match = re.search(r'\d{4}', user_message)
        if code_match:
            return handle_get_balance({'account_code': code_match.group()}, 'en')
        return jsonify({
            'type': 'error',
            'message': 'Please specify an account code (e.g., balance 1100)'
        }), 400

    # Find accounts
    find_keywords = ['find', 'search', '查找']
    if any(word in words for word in find_keywords):
        search_term = user_lower
        for keyword in find_keywords:
            search_term = search_term.replace(keyword, '', 1)
        search_term = search_term.strip()
        return handle_find_accounts({'search_term': search_term}, 'en')

    # Post only when the message actually looks like a transaction
    if looks_like_transaction(user_message):
        return handle_post_transaction(user_message, 'en')

    return jsonify({
        'type': 'chat',
        'message': "I'm here to help with accounting tasks. You can post a transaction, check balances, run trial balance, or search accounts."
    })


@app.route('/api/journals/csv')
def download_journals_csv():
    """Download all journal entries as CSV file."""
    # Get filter parameters
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    account_code = request.args.get('account_code')
    entry_id = request.args.get('entry_id')
    search = request.args.get('search', '').lower()

    # Get all entries
    cursor = ledger.conn.cursor()

    query = """
        SELECT entry_id, date, account_code, account_name,
               debit, credit, description, reference
        FROM journal_entries
        WHERE 1=1
    """
    params = []

    # Apply filters
    if date_from:
        query += " AND date >= ?"
        params.append(date_from)

    if date_to:
        query += " AND date <= ?"
        params.append(date_to)

    if account_code:
        query += " AND account_code = ?"
        params.append(account_code)

    if entry_id:
        query += " AND entry_id LIKE ?"
        params.append(f"%{entry_id}%")

    if search:
        query += " AND (description LIKE ? OR account_name LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])

    query += " ORDER BY date DESC, entry_id, account_code"

    cursor.execute(query, params)
    rows = cursor.fetchall()

    # Build CSV content as string
    csv_lines = []

    # Add header
    csv_lines.append('Date,Entry ID,Reference,Account Code,Account Name,Debit,Credit,Description')

    # Write data
    for row in rows:
        # Escape quotes
        entry_id = str(row[0]).replace('"', '""')
        date = str(row[1]).replace('"', '""')
        ref = str(row[7]).replace('"', '""') if row[7] else ''
        acc_code = str(row[2]).replace('"', '""')
        acc_name = str(row[3]).replace('"', '""')
        desc = str(row[6]).replace('"', '""')
        debit = row[4] if row[4] > 0 else ''
        credit = row[5] if row[5] > 0 else ''

        csv_lines.append(f'{date},"{entry_id}","{ref}","{acc_code}","{acc_name}",{debit},{credit},"{desc}"')

    # Convert to BytesIO
    csv_content = '\n'.join(csv_lines)
    output = BytesIO(csv_content.encode('utf-8'))

    # Create response
    filename = f"journal_entries_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    return send_file(
        output,
        mimetype='text/csv',
        as_attachment=True,
        download_name=filename
    )


if __name__ == '__main__':
    app.run(debug=True, port=5000)
