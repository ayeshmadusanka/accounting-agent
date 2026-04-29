// Accounting Agent Web Interface

class AccountingApp {
    constructor() {
        this.currentTab = 'journals';
        this.currentPage = 1;
        this.perPage = 50;
        this.totalPages = 1;
        this.filters = {
            date_from: '',
            date_to: '',
            account_code: '',
            entry_id: '',
            search: ''
        };

        this.init();
    }

    init() {
        this.setupEventListeners();
        this.loadAccounts();
        this.loadEntryIds();
        this.loadJournals();
        this.loadStats();
        this.setupChat();
    }

    setupEventListeners() {
        // Tab switching
        document.querySelectorAll('.tab').forEach(tab => {
            tab.addEventListener('click', (e) => {
                this.switchTab(e.target.dataset.tab);
            });
        });

        // Filter controls
        document.getElementById('apply-filters').addEventListener('click', () => this.applyFilters());
        document.getElementById('clear-filters').addEventListener('click', () => this.clearFilters());
        document.getElementById('refresh-data').addEventListener('click', () => this.loadJournals());

        // Pagination
        document.getElementById('prev-page').addEventListener('click', () => this.previousPage());
        document.getElementById('next-page').addEventListener('click', () => this.nextPage());

        // Trial balance refresh
        document.getElementById('refresh-trial-balance').addEventListener('click', () => this.loadTrialBalance());

        // Download buttons
        document.getElementById('download-journals-csv').addEventListener('click', () => this.downloadJournalsCSV());
        document.getElementById('download-trial-balance-csv').addEventListener('click', () => this.downloadTrialBalanceCSV());

        // Enter key on search
        document.getElementById('filter-search').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') this.applyFilters();
        });
    }

    switchTab(tabName) {
        // Update tab buttons
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');

        // Update content
        document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
        document.getElementById(`${tabName}-tab`).classList.add('active');

        this.currentTab = tabName;

        // Load data for the tab
        if (tabName === 'trial-balance') {
            this.loadTrialBalance();
        } else if (tabName === 'accounts') {
            this.loadAccountsTab();
        } else if (tabName === 'chat') {
            // Focus chat input when switching to chat tab
            setTimeout(() => this.chatInput?.focus(), 100);
        }
    }

    async loadJournals() {
        this.showLoading();

        try {
            const params = new URLSearchParams({
                page: this.currentPage,
                per_page: this.perPage,
                ...this.filters
            });

            const response = await fetch(`/api/journals?${params}`);
            const data = await response.json();

            this.displayJournals(data.journals);
            this.updatePagination(data.pagination);
            this.updateStats(data.journals);
        } catch (error) {
            console.error('Error loading journals:', error);
            this.showError('Failed to load journal entries');
        } finally {
            this.hideLoading();
        }
    }

    displayJournals(journals) {
        const tbody = document.getElementById('journal-tbody');

        if (journals.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center">No journal entries found</td></tr>';
            return;
        }

        tbody.innerHTML = journals.map(journal => {
            const rows = journal.lines.map((line, idx) => `
                <tr class="${idx === 0 ? 'journal-group-first' : ''} ${idx === journal.lines.length - 1 ? 'journal-group-last' : ''}">
                    ${idx === 0 ? `<td rowspan="${journal.lines.length}" class="journal-date">${this.formatDate(journal.date)}</td>` : ''}
                    ${idx === 0 ? `<td rowspan="${journal.lines.length}" class="journal-id">${journal.entry_id}</td>` : ''}
                    ${idx === 0 ? `<td rowspan="${journal.lines.length}" class="journal-description">${this.escapeHtml(journal.description)}</td>` : ''}
                    <td class="account-cell">
                        <span class="account-code">${line.account_code}</span>
                        <span class="account-name">${line.account_name}</span>
                    </td>
                    <td class="text-right ${line.debit > 0 ? 'debit-amount' : ''}">${line.debit > 0 ? this.formatCurrency(line.debit) : ''}</td>
                    <td class="text-right ${line.credit > 0 ? 'credit-amount' : ''}">${line.credit > 0 ? this.formatCurrency(line.credit) : ''}</td>
                </tr>
            `).join('');

            return rows;
        }).join('');
    }

    updateStats(journals) {
        const totalDebits = journals.reduce((sum, j) => sum + j.total_debit, 0);
        const totalCredits = journals.reduce((sum, j) => sum + j.total_credit, 0);

        document.getElementById('stat-debits').textContent = this.formatCurrency(totalDebits);
        document.getElementById('stat-credits').textContent = this.formatCurrency(totalCredits);
    }

    updatePagination(pagination) {
        this.totalPages = pagination.pages;
        this.currentPage = pagination.page;

        document.getElementById('stat-showing').textContent = pagination.page === 1 && pagination.total < this.perPage
            ? pagination.total
            : Math.min(pagination.page * this.perPage, pagination.total);
        document.getElementById('stat-total').textContent = pagination.total;

        document.getElementById('page-info').textContent = `Page ${pagination.page} of ${pagination.pages}`;
        document.getElementById('prev-page').disabled = pagination.page <= 1;
        document.getElementById('next-page').disabled = pagination.page >= pagination.pages;
    }

    async loadAccounts() {
        try {
            const response = await fetch('/api/accounts');
            const accounts = await response.json();

            const select = document.getElementById('filter-account');
            accounts.forEach(acc => {
                const option = document.createElement('option');
                option.value = acc.code;
                option.textContent = `${acc.code} - ${acc.name}`;
                select.appendChild(option);
            });
        } catch (error) {
            console.error('Error loading accounts:', error);
        }
    }

    async loadEntryIds() {
        try {
            const response = await fetch('/api/entry-groups');
            const entries = await response.json();

            const select = document.getElementById('filter-entry-id');
            entries.forEach(entry => {
                const option = document.createElement('option');
                option.value = entry.id;
                option.textContent = `${entry.id} - ${entry.date} - ${entry.description}`;
                select.appendChild(option);
            });
        } catch (error) {
            console.error('Error loading entry IDs:', error);
        }
    }

    async loadTrialBalance() {
        this.showLoading();

        try {
            const response = await fetch('/api/trial-balance');
            const data = await response.json();

            this.displayTrialBalance(data);
        } catch (error) {
            console.error('Error loading trial balance:', error);
            this.showError('Failed to load trial balance');
        } finally {
            this.hideLoading();
        }
    }

    displayTrialBalance(data) {
        const tbody = document.getElementById('trial-balance-tbody');

        // Update header stats
        document.getElementById('tb-status').textContent = data.balanced ? '✅ BALANCED' : '❌ NOT BALANCED';
        document.getElementById('tb-status').className = 'stat-value ' + (data.balanced ? 'success' : 'error');
        document.getElementById('tb-debits').textContent = this.formatCurrency(data.total_debits);
        document.getElementById('tb-credits').textContent = this.formatCurrency(data.total_credits);

        // Display accounts with non-zero balances
        const accounts = data.accounts.filter(a => a.balance !== 0);

        if (accounts.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center">No account balances to display</td></tr>';
            return;
        }

        tbody.innerHTML = accounts.map(acc => `
            <tr>
                <td class="account-code">${acc.account_code}</td>
                <td class="account-name">${acc.account_name}</td>
                <td class="text-right">${acc.debit_total > 0 ? this.formatCurrency(acc.debit_total) : '-'}</td>
                <td class="text-right">${acc.credit_total > 0 ? this.formatCurrency(acc.credit_total) : '-'}</td>
                <td class="text-right ${acc.balance >= 0 ? 'debit-amount' : 'credit-amount'}">${this.formatCurrency(Math.abs(acc.balance))}</td>
                <td class="text-center">${acc.normal_balance}</td>
                <td class="text-center">
                    <button class="btn btn-sm download-account-csv" data-account="${acc.account_code}" title="Download CSV for ${acc.account_name}">
                        📥
                    </button>
                </td>
            </tr>
        `).join('');

        // Add event listeners to download buttons
        document.querySelectorAll('.download-account-csv').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const accountCode = e.target.closest('button').dataset.account;
                this.downloadAccountCSV(accountCode);
            });
        });
    }

    async loadAccountsTab() {
        const grid = document.getElementById('accounts-grid');

        try {
            const response = await fetch('/api/accounts');
            const accounts = await response.json();

            // Group by account type
            const grouped = {
                'Assets (1000-1999)': accounts.filter(a => a.code >= '1000' && a.code < '2000'),
                'Liabilities (2000-2999)': accounts.filter(a => a.code >= '2000' && a.code < '3000'),
                'Equity (3000-3999)': accounts.filter(a => a.code >= '3000' && a.code < '4000'),
                'Revenue (4000-4999)': accounts.filter(a => a.code >= '4000' && a.code < '5000'),
                'Expenses (5000-8999)': accounts.filter(a => a.code >= '5000' && a.code < '9000')
            };

            grid.innerHTML = Object.entries(grouped).map(([type, accs]) => `
                <div class="account-group">
                    <h3 class="account-group-title">${type}</h3>
                    <div class="account-list">
                        ${accs.map(acc => `
                            <div class="account-item">
                                <span class="account-item-code">${acc.code}</span>
                                <span class="account-item-name">${acc.name}</span>
                                <span class="account-item-type">${acc.type}</span>
                            </div>
                        `).join('')}
                    </div>
                </div>
            `).join('');
        } catch (error) {
            console.error('Error loading accounts:', error);
            grid.innerHTML = '<div class="error">Failed to load accounts</div>';
        }
    }

    async loadStats() {
        try {
            const response = await fetch('/api/stats');
            const stats = await response.json();
            console.log('Stats:', stats);
        } catch (error) {
            console.error('Error loading stats:', error);
        }
    }

    applyFilters() {
        this.filters = {
            date_from: document.getElementById('filter-date-from').value,
            date_to: document.getElementById('filter-date-to').value,
            account_code: document.getElementById('filter-account').value,
            entry_id: document.getElementById('filter-entry-id').value,
            search: document.getElementById('filter-search').value
        };

        this.currentPage = 1;
        this.loadJournals();
    }

    clearFilters() {
        document.getElementById('filter-date-from').value = '';
        document.getElementById('filter-date-to').value = '';
        document.getElementById('filter-account').value = '';
        document.getElementById('filter-entry-id').value = '';
        document.getElementById('filter-search').value = '';

        this.filters = {
            date_from: '',
            date_to: '',
            account_code: '',
            entry_id: '',
            search: ''
        };

        this.currentPage = 1;
        this.loadJournals();
    }

    previousPage() {
        if (this.currentPage > 1) {
            this.currentPage--;
            this.loadJournals();
        }
    }

    nextPage() {
        if (this.currentPage < this.totalPages) {
            this.currentPage++;
            this.loadJournals();
        }
    }

    showLoading() {
        document.getElementById('loading-overlay').classList.add('active');
    }

    hideLoading() {
        document.getElementById('loading-overlay').classList.remove('active');
    }

    showError(message) {
        // Simple alert for now, could be enhanced with a toast notification
        alert(message);
    }

    formatDate(dateStr) {
        const date = new Date(dateStr);
        return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
    }

    formatCurrency(amount) {
        return new Intl.NumberFormat('en-US', {
            style: 'currency',
            currency: 'USD'
        }).format(amount);
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    async downloadAccountCSV(accountCode) {
        try {
            const response = await fetch(`/api/account/${accountCode}/csv`);

            if (!response.ok) {
                throw new Error('Failed to download CSV');
            }

            // Get filename from headers
            const contentDisposition = response.headers.get('Content-Disposition');
            let filename = `account_${accountCode}.csv`;

            if (contentDisposition) {
                const filenameMatch = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
                if (filenameMatch && filenameMatch[1]) {
                    filename = filenameMatch[1].replace(/['"]/g, '');
                }
            }

            // Download the file
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);
        } catch (error) {
            console.error('Error downloading CSV:', error);
            this.showError('Failed to download CSV file');
        }
    }

    async downloadTrialBalanceCSV() {
        try {
            const response = await fetch('/api/trial-balance/csv');

            if (!response.ok) {
                throw new Error('Failed to download CSV');
            }

            const contentDisposition = response.headers.get('Content-Disposition');
            let filename = 'trial_balance.csv';

            if (contentDisposition) {
                const filenameMatch = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
                if (filenameMatch && filenameMatch[1]) {
                    filename = filenameMatch[1].replace(/['"]/g, '');
                }
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);
        } catch (error) {
            console.error('Error downloading trial balance CSV:', error);
            this.showError('Failed to download trial balance CSV');
        }
    }

    async downloadJournalsCSV() {
        try {
            // Get current filters
            const params = new URLSearchParams(this.filters);
            const response = await fetch(`/api/journals/csv?${params}`);

            if (!response.ok) {
                throw new Error('Failed to download CSV');
            }

            const contentDisposition = response.headers.get('Content-Disposition');
            let filename = 'journal_entries.csv';

            if (contentDisposition) {
                const filenameMatch = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
                if (filenameMatch && filenameMatch[1]) {
                    filename = filenameMatch[1].replace(/['"]/g, '');
                }
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);
        } catch (error) {
            console.error('Error downloading journals CSV:', error);
            this.showError('Failed to download journals CSV');
        }
    }

    setupChat() {
        this.chatInput = document.getElementById('chat-input');
        this.chatSendBtn = document.getElementById('chat-send');
        this.chatMessages = document.getElementById('chat-messages');

        // Send button click
        this.chatSendBtn.addEventListener('click', () => this.sendChatMessage());

        // Enter key to send (Shift+Enter for new line)
        this.chatInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendChatMessage();
            }
        });

        // Quick action buttons
        document.querySelectorAll('.quick-action').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const message = e.target.dataset.message;
                this.chatInput.value = message;
                this.sendChatMessage();
            });
        });

        // Focus input on load
        this.chatInput.focus();
    }

    async sendChatMessage() {
        const message = this.chatInput.value.trim();
        if (!message) return;

        // Clear input
        this.chatInput.value = '';

        // Add user message to chat
        this.addChatMessage(message, 'user');

        // Disable input while processing
        this.chatInput.disabled = true;
        this.chatSendBtn.disabled = true;

        // Show typing indicator
        this.showTypingIndicator();

        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ message })
            });

            const data = await response.json();

            // Remove typing indicator
            this.hideTypingIndicator();

            // Add bot response
            if (response.ok) {
                this.addChatMessage(data.message, 'bot', data.type, data.data);

                // If a transaction was posted, refresh the journals
                if (data.type === 'transaction') {
                    this.loadJournals();
                }
                // For chat messages, don't refresh journals - just display the response
            } else {
                this.addChatMessage(data.message || 'An error occurred', 'bot', 'error');
            }
        } catch (error) {
            this.hideTypingIndicator();
            this.addChatMessage('Sorry, I encountered an error processing your request.', 'bot', 'error');
            console.error('Chat error:', error);
        } finally {
            this.chatInput.disabled = false;
            this.chatSendBtn.disabled = false;
            this.chatInput.focus();
        }
    }

    addChatMessage(content, type, messageType = 'normal', data = null) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${type}-message`;

        if (messageType === 'error') {
            messageDiv.classList.add('message-error');
        } else if (messageType === 'transaction') {
            messageDiv.classList.add('message-success');
        }

        const avatar = type === 'user' ? '👤' : '🤖';

        // Format content with line breaks and markdown-style bold
        let formattedContent = content
            .replace(/\n/g, '<br>')
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/• (.*?):/g, '<span class="chat-bullet">$1:</span>');

        // Add "View in Journal" button ONLY for successful transactions, NOT for chat messages
        let actionButton = '';
        if (messageType === 'transaction' && data) {
            actionButton = `
                <button class="view-journal-btn" onclick="app.switchTab('journals')">
                    📊 View in Journal Entries
                </button>
            `;
        }

        messageDiv.innerHTML = `
            <div class="message-avatar">${avatar}</div>
            <div class="message-content">
                <div class="message-bubble">${formattedContent}</div>
                ${actionButton}
                <div class="message-timestamp">${this.formatTimestamp(new Date())}</div>
            </div>
        `;

        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }

    showTypingIndicator() {
        const typingDiv = document.createElement('div');
        typingDiv.className = 'message bot-message';
        typingDiv.id = 'typing-indicator';
        typingDiv.innerHTML = `
            <div class="message-avatar">🤖</div>
            <div class="message-content">
                <div class="typing-indicator">
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                </div>
            </div>
        `;
        this.chatMessages.appendChild(typingDiv);
        this.scrollToBottom();
    }

    hideTypingIndicator() {
        const indicator = document.getElementById('typing-indicator');
        if (indicator) {
            indicator.remove();
        }
    }

    scrollToBottom() {
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }

    formatTimestamp(date) {
        return date.toLocaleTimeString('en-US', {
            hour: 'numeric',
            minute: '2-digit'
        });
    }
}

// Initialize app when DOM is ready
let app;
document.addEventListener('DOMContentLoaded', () => {
    app = new AccountingApp();
});
