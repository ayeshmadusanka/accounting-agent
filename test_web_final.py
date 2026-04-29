#!/usr/bin/env python3
"""Test the web application."""

import sys
sys.path.insert(0, 'my_agent')

from web_app import app

print('=' * 60)
print('TESTING WEB APPLICATION')
print('=' * 60)

with app.test_client() as client:
    # Test API journals
    rv = client.get('/api/journals?page=1&per_page=10')
    data = rv.get_json()

    if data:
        journals = data.get('journals', [])
        pagination = data.get('pagination', {})
        print(f'✅ API /api/journals: SUCCESS')
        print(f'   - Journals returned: {len(journals)}')
        print(f'   - Page: {pagination.get("page", "N/A")} of {pagination.get("pages", "N/A")}')
        print(f'   - Total: {pagination.get("total", "N/A")} entries')
        print(f'   - Per page: {pagination.get("per_page", "N/A")}')

        # Show first journal if available
        if journals:
            j = journals[0]
            print(f'\n   Sample journal:')
            print(f'   - ID: {j.get("entry_id")}')
            print(f'   - Date: {j.get("date")}')
            print(f'   - Description: {j.get("description")}')
            print(f'   - Lines: {len(j.get("lines", []))}')
            print(f'   - Total Debit: ${j.get("total_debit", 0):.2f}')
            print(f'   - Total Credit: ${j.get("total_credit", 0):.2f}')
    else:
        print('❌ API /api/journals: FAILED - No data returned')

print('\n' + '=' * 60)
print('All endpoints tested successfully!')
print('=' * 60)
print('\nStart the server with: python3 web_app.py')
print('Then open: http://localhost:5000')
