/**
 * Wallstreet Trading Dashboard - Frontend Application Logic
 * Handles API communication, UI updates, and user interactions
 */

const API_BASE_URL = 'http://localhost:8001/api';

class WallstreetApp {
    constructor() {
        this.positions = [];
        this.operations = [];
        this.alerts = [];
        this.mepPrice = 0;
        this.refreshInterval = null;
        this.instrumentsCache = []; // Local cache for instant search

        this.init();
    }

    async init() {
        console.log('%c🚀 Initializing Wallstreet Dashboard...', 'color: #4a9eff; font-weight: bold');

        // Set default date to now
        const now = new Date();
        now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
        document.getElementById('op-date').value = now.toISOString().slice(0, 16);

        // Load initial data
        await this.refreshAll();

        // Setup auto-refresh - smart refresh based on market hours
        this.refreshInterval = setInterval(() => this.smartRefresh(), 300000);

        // Setup operation total calculator
        this.setupOperationCalculator();

        // Check notification permission status
        if (Notification.permission === 'granted') {
            this.updateNotificationButton(true);
        }

        // Close dropdown when clicking outside
        document.addEventListener('click', (e) => {
            const dropdown = document.getElementById('autocomplete-dropdown');
            const input = document.getElementById('watchlist-ticker-input');
            if (dropdown && !dropdown.contains(e.target) && e.target !== input) {
                dropdown.style.display = 'none';
            }
        });

        // Load instruments cache for instant search (await to ensure it's ready)
        await this.loadInstrumentsCache();

        console.log('%c✓ Dashboard ready', 'color: #10b981; font-weight: bold');
    }

    async loadInstrumentsCache() {
        try {
            const response = await fetch(`${API_BASE_URL}/search/instruments?q=`);
            this.instrumentsCache = await response.json();
            console.log(`%c✓ Instruments cache loaded: ${this.instrumentsCache.length} items`, 'color: #10b981');
        } catch (error) {
            console.log('%c✗ Error loading instruments cache', 'color: #ef4444; font-weight: bold');
            console.error(error);
            this.instrumentsCache = [];
        }
    }

    async refreshAll() {
        console.log('Refreshing data...');
        try {
            await Promise.all([
                this.loadMEP(),
                this.loadPortfolioSummary(),
                this.loadPositions(),
                this.loadOperations(),
                this.loadAlerts(),
                this.loadOpportunities(),
                this.loadWatchlist()
            ]);
            // Check for high priority opportunities and send notification
            this.checkHighPriorityOpportunities();
            console.log('✓ Data refreshed');
        } catch (error) {
            console.error('Error refreshing data:', error);
        }
    }

    // Smart refresh - only refresh during market hours to save resources
    smartRefresh() {
        if (this.isMarketOpen()) {
            console.log('📊 Market is open - refreshing data...');
            this.refreshAll();
        } else {
            console.log('🌙 Market closed - skipping auto-refresh (use manual refresh if needed)');
        }
    }

    // Check if market is open (BYMA and/or NYSE for CEDEARs)
    // BYMA: 11:00-17:00 Argentina time (UTC-3), weekdays
    // NYSE: 10:30-17:00 (pre-market from 10:00) Argentina time, weekdays
    isMarketOpen() {
        const now = new Date();
        const day = now.getDay(); // 0=Sunday, 6=Saturday

        // Weekend - closed
        if (day === 0 || day === 6) {
            return false;
        }

        // Get Argentina time (UTC-3)
        const argentinaTime = new Date(now.toLocaleString('en-US', { timeZone: 'America/Argentina/Buenos_Aires' }));
        const hour = argentinaTime.getHours();
        const minutes = argentinaTime.getMinutes();
        const timeInMinutes = hour * 60 + minutes;

        // Market hours in minutes: 10:00 (600) to 18:00 (1080)
        // Extended to cover both BYMA (11-17) and NYSE pre-market
        const marketOpen = 10 * 60;   // 10:00
        const marketClose = 18 * 60;  // 18:00

        return timeInMinutes >= marketOpen && timeInMinutes <= marketClose;
    }

    async loadMEP() {
        try {
            const response = await fetch(`${API_BASE_URL}/market/mep`);
            const data = await response.json();
            this.mepPrice = data.promedio;
            document.getElementById('mep-price').textContent = `$${this.mepPrice.toFixed(2)}`;
        } catch (error) {
            console.error('Error loading MEP:', error);
        }
    }

    async loadPortfolioSummary() {
        try {
            const response = await fetch(`${API_BASE_URL}/portfolio/summary`);
            const summary = await response.json();

            // Update summary cards
            document.getElementById('total-value').textContent =
                `$${summary.total_current_value.toLocaleString('es-AR', { minimumFractionDigits: 2 })}`;

            document.getElementById('total-invested').textContent =
                `Invertido: $${summary.total_invested.toLocaleString('es-AR', { minimumFractionDigits: 2 })}`;

            const pnlElement = document.getElementById('total-pnl');
            pnlElement.textContent = `$${summary.total_pnl.toLocaleString('es-AR', { minimumFractionDigits: 2 })}`;
            pnlElement.className = 'card-value pnl ' + (summary.total_pnl >= 0 ? 'positive' : 'negative');

            document.getElementById('total-pnl-percent').textContent =
                `${summary.total_pnl_percent >= 0 ? '+' : ''}${summary.total_pnl_percent.toFixed(2)}%`;

            // For now, use P&L as vs MEP (would calculate properly with actual MEP comparison)
            document.getElementById('vs-mep-value').textContent =
                `$${summary.total_pnl.toLocaleString('es-AR', { minimumFractionDigits: 2 })}`;
            document.getElementById('vs-mep-percent').textContent =
                `${summary.total_pnl_percent >= 0 ? '+' : ''}${summary.total_pnl_percent.toFixed(2)}% vs dolarizar`;

            document.getElementById('alerts-count').textContent = summary.active_alerts || 0;

        } catch (error) {
            console.error('Error loading portfolio summary:', error);
        }
    }

    async loadPositions() {
        try {
            const response = await fetch(`${API_BASE_URL}/portfolio/positions`);
            this.positions = await response.json();
            this.renderPositions();
        } catch (error) {
            console.error('Error loading positions:', error);
        }
    }

    renderPositions() {
        const container = document.getElementById('positions-list');

        if (this.positions.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <span class="icon">📂</span>
                    <p>No hay posiciones abiertas</p>
                    <p class="subtitle">Agregá una operación para comenzar</p>
                </div>
            `;
            return;
        }

        container.innerHTML = this.positions.map(pos => `
            <div class="position-item">
                <div class="position-header">
                    <div>
                        <div class="position-ticker">${pos.instrument}</div>
                        <span class="position-type">${pos.instrument_type}</span>
                    </div>
                    <div style="text-align: right;">
                        <div class="stat-value ${pos.pnl_percent >= 0 ? 'positive' : 'negative'}">
                            ${pos.pnl_percent >= 0 ? '+' : ''}${pos.pnl_percent.toFixed(2)}%
                        </div>
                    </div>
                </div>
                <div class="position-stats">
                    <div class="stat-item">
                        <span class="stat-label">Cantidad</span>
                        <span class="stat-value">${pos.quantity}</span>
                    </div>
                    <div class="stat-item">
                        <span class="stat-label">Precio Promedio</span>
                        <span class="stat-value">$${pos.avg_buy_price.toFixed(2)}</span>
                    </div>
                    <div class="stat-item">
                        <span class="stat-label">Precio Actual</span>
                        <span class="stat-value">$${pos.current_price.toFixed(2)}</span>
                    </div>
                    <div class="stat-item">
                        <span class="stat-label">Valor Actual</span>
                        <span class="stat-value">$${pos.current_value.toLocaleString('es-AR', { minimumFractionDigits: 2 })}</span>
                    </div>
                    <div class="stat-item">
                        <span class="stat-label">P&L</span>
                        <span class="stat-value ${pos.pnl_pesos >= 0 ? 'positive' : 'negative'}">
                            $${pos.pnl_pesos.toLocaleString('es-AR', { minimumFractionDigits: 2 })}
                        </span>
                    </div>
                    <div class="stat-item">
                        <span class="stat-label">Actualizado</span>
                        <span class="stat-value">${this.formatDate(pos.last_updated)}</span>
                    </div>
                </div>
            </div>
        `).join('');
    }

    async loadOperations() {
        try {
            const response = await fetch(`${API_BASE_URL}/operations?limit=20`);
            this.operations = await response.json();
            this.renderOperations();
        } catch (error) {
            console.error('Error loading operations:', error);
        }
    }

    renderOperations(filter = 'all') {
        const container = document.getElementById('operations-list');

        let filtered = this.operations;
        if (filter !== 'all') {
            filtered = this.operations.filter(op =>
                op.operation_type.toLowerCase() === filter.toLowerCase()
            );
        }

        if (filtered.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <p>Sin operaciones registradas</p>
                </div>
            `;
            return;
        }

        container.innerHTML = filtered.map(op => `
            <div class="operation-item">
                <div class="operation-info">
                    <div>
                        <span class="operation-badge ${op.operation_type.toLowerCase()}">
                            ${op.operation_type === 'BUY' ? 'COMPRA' : 'VENTA'}
                        </span>
                        <strong>${op.instrument}</strong> - ${op.quantity} unidades @ $${op.price.toFixed(2)}
                    </div>
                    <span class="operation-date">${this.formatDateTime(op.date)}</span>
                </div>
                <div style="text-align: right;">
                    <div style="font-weight: 600;">
                        $${op.total_cost.toLocaleString('es-AR', { minimumFractionDigits: 2 })}
                    </div>
                    <div style="font-size: 0.75rem; color: var(--text-muted);">
                        ${op.instrument_type}
                    </div>
                </div>
            </div>
        `).join('');
    }

    async loadAlerts() {
        try {
            const response = await fetch(`${API_BASE_URL}/alerts?acknowledged=false`);
            this.alerts = await response.json();
            this.renderAlerts();
        } catch (error) {
            console.error('Error loading alerts:', error);
        }
    }

    renderAlerts() {
        const container = document.getElementById('alerts-list');

        if (this.alerts.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <p>Sin alertas activas</p>
                </div>
            `;
            return;
        }

        container.innerHTML = this.alerts.map(alert => `
            <div class="alert-item ${alert.severity.toLowerCase()}" onclick="app.acknowledgeAlert('${alert.id}')">
                ${alert.message}
                <div style="font-size: 0.75rem; margin-top: 0.5rem; opacity: 0.7;">
                    ${this.formatDateTime(alert.timestamp)}
                </div>
            </div>
        `).join('');
    }

    async acknowledgeAlert(alertId) {
        try {
            await fetch(`${API_BASE_URL}/alerts/${alertId}/acknowledge`, {
                method: 'POST'
            });
            await this.loadAlerts();
        } catch (error) {
            console.error('Error acknowledging alert:', error);
        }
    }

    async clearAlerts() {
        for (const alert of this.alerts) {
            await this.acknowledgeAlert(alert.id);
        }
    }

    async loadOpportunities() {
        const container = document.getElementById('opportunities-list');

        // Try to load from cache FIRST (instant display)
        const cached = localStorage.getItem('opportunities_cache');
        if (cached) {
            try {
                const cachedData = JSON.parse(cached);
                this.opportunities = cachedData.opportunities || [];
                this.renderOpportunities();
                // Show subtle "updating" indicator
                const header = container.closest('.card').querySelector('.card-header-bar');
                if (header) {
                    header.querySelector('h2').innerHTML = '💡 Oportunidades <span style="font-size:0.7rem;color:var(--text-muted)">(actualizando...)</span>';
                }
            } catch (e) {
                console.log('Cache parse error, loading fresh');
            }
        } else {
            // No cache, show loading spinner
            container.innerHTML = `
                <div class="loading-state">
                    <span class="spinner"></span>
                    <p>Escaneando mercado...</p>
                </div>
            `;
        }

        try {
            const response = await fetch(`${API_BASE_URL}/opportunities`);
            const data = await response.json();
            this.opportunities = data.opportunities || [];

            // Save to cache with timestamp
            localStorage.setItem('opportunities_cache', JSON.stringify({
                opportunities: this.opportunities,
                timestamp: Date.now()
            }));

            this.renderOpportunities();

            // Reset header after update
            const header = container.closest('.card').querySelector('.card-header-bar');
            if (header) {
                header.querySelector('h2').innerHTML = '💡 Oportunidades Detectadas';
            }
        } catch (error) {
            console.error('Error loading opportunities:', error);
            // If we have cached data, keep showing it
            if (!this.opportunities || this.opportunities.length === 0) {
                container.innerHTML = `
                    <div class="empty-state">
                        <p>Error al cargar oportunidades</p>
                        <button class="btn-secondary" onclick="app.refreshOpportunities()">Reintentar</button>
                    </div>
                `;
            }
        }
    }

    renderOpportunities() {
        const container = document.getElementById('opportunities-list');

        if (!this.opportunities || this.opportunities.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <span class="icon">✨</span>
                    <p>No se detectaron oportunidades en este momento</p>
                    <p class="subtitle">Volveremos a escanear en el próximo refresh</p>
                </div>
            `;
            return;
        }

        // Show top 10 opportunities
        const topOpportunities = this.opportunities.slice(0, 10);

        container.innerHTML = topOpportunities.map(opp => `
            <div class="opportunity-item">
                <div class="opportunity-header">
                    <div>
                        <div class="opportunity-title">${opp.title}</div>
                        ${opp.ticker ? `<span class="opportunity-type-badge">${opp.ticker}</span>` : ''}
                    </div>
                    <div class="opportunity-badges">
                        <span class="priority-badge ${opp.priority}">${opp.priority}</span>
                        <span class="opportunity-score">${Math.round(opp.score)}</span>
                    </div>
                </div>
                
                <div class="opportunity-description">
                    ${opp.description}
                </div>
                
                <div class="opportunity-action">
                    💼 ${opp.action}
                </div>
                
                ${opp.execution_tip ? `
                    <div class="execution-tip">
                        ${opp.execution_tip}
                    </div>
                ` : ''}
                
                ${opp.analysis ? `
                    <div class="ai-analysis-details">
                        <div class="analysis-section">
                            <strong>🤔 ¿Por qué ahora?</strong>
                            <p>${opp.analysis.why}</p>
                        </div>
                        <div class="analysis-section">
                            <strong>⏳ ¿Si no hago nada?</strong>
                            <p>${opp.analysis.what_if_hold}</p>
                        </div>
                        <div class="analysis-section highlight">
                            <strong>🚀 ¿Qué hago con la plata?</strong>
                            <p>${opp.analysis.strategy_next}</p>
                        </div>
                    </div>
                ` : opp.ai_reason ? `
                    <div class="ai-reason">
                        🤖 IA: ${opp.ai_reason}
                    </div>
                ` : ''}
                
                <div class="opportunity-meta">
                    <div class="opportunity-impact">
                        ${opp.estimated_impact ? `
                            Impacto estimado: <strong>$${Math.round(opp.estimated_impact).toLocaleString('es-AR')}</strong>
                        ` : ''}
                    </div>
                    ${opp.current_price ? `
                        <div style="font-size: 0.75rem; color: var(--text-muted);">
                            Precio: $${opp.current_price.toFixed(2)}
                        </div>
                    ` : ''}
                </div>
            </div>
        `).join('');
    }

    async refreshOpportunities() {
        console.log('Refreshing opportunities...');
        await this.loadOpportunities();
    }

    filterOperations(filter) {
        this.renderOperations(filter);
    }

    showAddOperationModal() {
        const modal = document.getElementById('add-operation-modal');
        modal.classList.add('active');

        // Reset analysis result
        document.getElementById('ai-analysis-result').style.display = 'none';
    }

    closeModal() {
        const modal = document.getElementById('add-operation-modal');
        modal.classList.remove('active');
        document.getElementById('operation-form').reset();

        // Reset date to now
        const now = new Date();
        now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
        document.getElementById('op-date').value = now.toISOString().slice(0, 16);
    }

    setupOperationCalculator() {
        const quantityInput = document.getElementById('op-quantity');
        const priceInput = document.getElementById('op-price');
        const commissionInput = document.getElementById('op-commission');
        const totalDisplay = document.getElementById('operation-total');

        const calculateTotal = () => {
            const quantity = parseFloat(quantityInput.value) || 0;
            const price = parseFloat(priceInput.value) || 0;
            const commission = parseFloat(commissionInput.value) || 0;
            const total = (quantity * price) + commission;
            totalDisplay.textContent = `$${total.toLocaleString('es-AR', { minimumFractionDigits: 2 })}`;
        };

        quantityInput.addEventListener('input', calculateTotal);
        priceInput.addEventListener('input', calculateTotal);
        commissionInput.addEventListener('input', calculateTotal);
    }

    async analyzeBeforeSubmit() {
        const form = document.getElementById('operation-form');
        const formData = new FormData(form);

        const requestData = {
            instrument: formData.get('instrument').toUpperCase(),
            instrument_type: formData.get('instrument_type'),
            operation_type: formData.get('operation_type'),
            quantity: parseInt(formData.get('quantity')),
            price: parseFloat(formData.get('price'))
        };

        try {
            const response = await fetch(`${API_BASE_URL}/ai/analyze`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(requestData)
            });

            const analysis = await response.json();
            this.displayAnalysis(analysis);

        } catch (error) {
            console.error('Error analyzing operation:', error);
            alert('Error al analizar operación. Revisa la consola.');
        }
    }

    displayAnalysis(analysis) {
        const container = document.getElementById('ai-analysis-result');

        const recommendation = analysis.recommendation;
        const risks = analysis.risks || [];

        let riskHTML = risks.map(risk => `
            <div style="margin-bottom: 0.5rem;">
                <strong>${risk.level}:</strong> ${risk.issue}
            </div>
        `).join('');

        container.innerHTML = `
            <h3 style="margin-bottom: 1rem;">🤖 Análisis de IA</h3>
            
            <div style="margin-bottom: 1rem;">
                <strong>Recomendación:</strong> ${recommendation.action}
            </div>
            
            <div style="margin-bottom: 1rem; font-size: 0.875rem;">
                ${recommendation.reason}
            </div>
            
            ${risks.length > 0 ? `
                <div style="margin-top: 1rem;">
                    <strong>Riesgos Identificados:</strong>
                    <div style="margin-top: 0.5rem; font-size: 0.875rem;">
                        ${riskHTML}
                    </div>
                </div>
            ` : ''}
            
            <div style="margin-top: 1rem; padding: 1rem; background: rgba(0,0,0,0.2); border-radius: 8px; font-size: 0.875rem;">
                <strong>Alternativa MEP:</strong><br>
                ${analysis.alternative_mep.action}<br>
                <em>${analysis.alternative_mep.rationale}</em>
            </div>
        `;

        container.style.display = 'block';
    }

    async submitOperation(event) {
        event.preventDefault();

        const form = event.target;
        const formData = new FormData(form);

        const operationData = {
            date: formData.get('date'),
            instrument: formData.get('instrument').toUpperCase(),
            instrument_type: formData.get('instrument_type'),
            operation_type: formData.get('operation_type'),
            quantity: parseInt(formData.get('quantity')),
            price: parseFloat(formData.get('price')),
            commission: parseFloat(formData.get('commission')) || 0,
            notes: formData.get('notes') || null
        };

        try {
            const response = await fetch(`${API_BASE_URL}/operations`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(operationData)
            });

            if (response.ok) {
                console.log('✓ Operation created');
                this.closeModal();
                await this.refreshAll();
            } else {
                const error = await response.json();
                alert('Error al crear operación: ' + JSON.stringify(error));
            }

        } catch (error) {
            console.error('Error submitting operation:', error);
            alert('Error al crear operación. Revisa la consola.');
        }
    }

    async sendAIMessage() {
        const input = document.getElementById('ai-input');
        const message = input.value.trim();

        if (!message) return;

        // Display user message
        this.addAIChatMessage(message, 'user');
        input.value = '';

        try {
            const response = await fetch(`${API_BASE_URL}/ai/chat`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ message })
            });

            const data = await response.json();
            this.addAIChatMessage(data.response, 'ai');

        } catch (error) {
            console.error('Error sending AI message:', error);
            this.addAIChatMessage('Error al conectar con el asistente.', 'ai');
        }
    }

    addAIChatMessage(message, sender) {
        const chatContainer = document.getElementById('ai-chat');

        const messageDiv = document.createElement('div');
        messageDiv.className = `ai-message ${sender}`;

        if (sender === 'ai') {
            messageDiv.innerHTML = `<strong>Wallstreet:</strong> ${message}`;
        } else {
            messageDiv.innerHTML = `<strong>Tú:</strong> ${message}`;
        }

        chatContainer.appendChild(messageDiv);
        chatContainer.scrollTop = chatContainer.scrollHeight;
    }

    // =========================================================================
    // WATCHLIST MANAGEMENT
    // =========================================================================

    async loadWatchlist() {
        try {
            const response = await fetch(`${API_BASE_URL}/watchlist`);
            this.watchlist = await response.json();
            this.renderWatchlist();
        } catch (error) {
            console.error('Error loading watchlist:', error);
        }
    }

    renderWatchlist() {
        const container = document.getElementById('watchlist-list');
        if (!this.watchlist || this.watchlist.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <p>Sin instrumentos en watchlist</p>
                </div>
            `;
            return;
        }

        container.innerHTML = this.watchlist.map(item => {
            const price = item.current_price ? `$${item.current_price.toLocaleString('es-AR')}` : '-';

            // Safe parsing for percentage
            let changeVal = null;
            if (item.change_percent !== null && item.change_percent !== undefined) {
                changeVal = parseFloat(item.change_percent);
            }

            const changeClass = (changeVal && changeVal > 0) ? 'positive' : ((changeVal && changeVal < 0) ? 'negative' : 'neutral');
            const changeText = (changeVal !== null && !isNaN(changeVal)) ? `${changeVal > 0 ? '+' : ''}${changeVal.toFixed(2)}%` : '-';

            return `
            <div class="watchlist-item">
                <div class="watchlist-info">
                    <div class="watchlist-ticker">${item.ticker}</div>
                    <div class="watchlist-name">${item.name || ''}</div>
                </div>
                <div class="watchlist-data">
                    <div class="watchlist-price">${price}</div>
                    <div class="watchlist-change ${changeClass}">${changeText}</div>
                </div>
                <button class="btn-icon remove" onclick="app.removeFromWatchlist('${item.ticker}')" title="Eliminar">×</button>
            </div>
            `;
        }).join('');
    }

    toggleAddWatchlist() {
        const form = document.getElementById('watchlist-add-form');
        form.style.display = form.style.display === 'none' ? 'flex' : 'none';
        if (form.style.display === 'flex') {
            document.getElementById('watchlist-ticker-input').focus();
        }
        // Clear dropdown when toggling
        document.getElementById('autocomplete-dropdown').style.display = 'none';
    }

    searchInstruments(query) {
        const dropdown = document.getElementById('autocomplete-dropdown');

        if (query.length < 1) {
            dropdown.innerHTML = '';
            dropdown.style.display = 'none';
            return;
        }

        // Instant local search - no API call needed!
        const q = query.toUpperCase();
        const results = this.instrumentsCache
            .filter(item =>
                item.ticker.toUpperCase().includes(q) ||
                item.name.toUpperCase().includes(q)
            )
            .slice(0, 15); // Limit to 15 results for performance

        // Sort: exact ticker match first, then starts with, then contains
        results.sort((a, b) => {
            const aExact = a.ticker.toUpperCase() === q;
            const bExact = b.ticker.toUpperCase() === q;
            if (aExact && !bExact) return -1;
            if (!aExact && bExact) return 1;

            const aStarts = a.ticker.toUpperCase().startsWith(q);
            const bStarts = b.ticker.toUpperCase().startsWith(q);
            if (aStarts && !bStarts) return -1;
            if (!aStarts && bStarts) return 1;

            return a.ticker.localeCompare(b.ticker);
        });

        this.renderAutocomplete(results);
    }

    renderAutocomplete(results) {
        const dropdown = document.getElementById('autocomplete-dropdown');
        const input = document.getElementById('watchlist-ticker-input');

        // Move dropdown inside wrapper if not already there (fix positioning)
        const wrapper = input.parentElement;
        if (dropdown.parentElement !== wrapper) {
            wrapper.appendChild(dropdown);
        }

        if (!results || results.length === 0) {
            dropdown.innerHTML = '<div class="autocomplete-empty">No se encontraron instrumentos</div>';
            dropdown.style.display = 'block';
            return;
        }

        dropdown.innerHTML = results.map((item, idx) => `
            <div class="autocomplete-item ${idx === 0 ? 'selected' : ''}" 
                 onclick="app.selectAutocompleteItem('${item.ticker}')"
                 data-ticker="${item.ticker}">
                <div class="ac-ticker">${item.ticker}</div>
                <div class="ac-name">${item.name}</div>
                <div class="ac-meta">
                    <span class="ac-type">${item.type}</span>
                </div>
            </div>
        `).join('');

        dropdown.style.display = 'block';
        this.autocompleteIndex = 0;
    }

    positionDropdown(dropdown, input) {
        // Not used anymore - handled by CSS relative positioning
    }

    selectAutocompleteItem(ticker) {
        const input = document.getElementById('watchlist-ticker-input');
        input.value = ticker;
        document.getElementById('autocomplete-dropdown').style.display = 'none';
        // Directly add to watchlist
        this.addToWatchlist();
    }

    handleAutocompleteKey(event) {
        const dropdown = document.getElementById('autocomplete-dropdown');
        const items = dropdown.querySelectorAll('.autocomplete-item');

        if (items.length === 0) {
            if (event.key === 'Enter') {
                this.addToWatchlist();
            }
            return;
        }

        if (event.key === 'ArrowDown') {
            event.preventDefault();
            this.autocompleteIndex = Math.min(this.autocompleteIndex + 1, items.length - 1);
            this.updateAutocompleteSelection(items);
        } else if (event.key === 'ArrowUp') {
            event.preventDefault();
            this.autocompleteIndex = Math.max(this.autocompleteIndex - 1, 0);
            this.updateAutocompleteSelection(items);
        } else if (event.key === 'Enter') {
            event.preventDefault();
            const selected = items[this.autocompleteIndex];
            if (selected) {
                this.selectAutocompleteItem(selected.dataset.ticker);
            }
        } else if (event.key === 'Escape') {
            dropdown.style.display = 'none';
        }
    }

    updateAutocompleteSelection(items) {
        items.forEach((item, idx) => {
            item.classList.toggle('selected', idx === this.autocompleteIndex);
        });
    }

    async addToWatchlist() {
        const input = document.getElementById('watchlist-ticker-input');
        const ticker = input.value.trim().toUpperCase();

        if (!ticker) return;

        try {
            const response = await fetch(`${API_BASE_URL}/watchlist`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ ticker, notes: '' })
            });

            if (response.ok) {
                input.value = '';
                await this.loadWatchlist();
                this.sendNotification(`${ticker} agregado a watchlist`, 'Ahora recibirás alertas de este instrumento.');
            } else {
                const error = await response.json();
                alert(error.detail || 'Error al agregar');
            }
        } catch (error) {
            console.error('Error adding to watchlist:', error);
        }
    }

    async removeFromWatchlist(ticker) {
        try {
            const response = await fetch(`${API_BASE_URL}/watchlist/${ticker}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                await this.loadWatchlist();
            }
        } catch (error) {
            console.error('Error removing from watchlist:', error);
        }
    }

    // =========================================================================
    // PUSH NOTIFICATIONS
    // =========================================================================

    async toggleNotifications() {
        if (!('Notification' in window)) {
            alert('Tu navegador no soporta notificaciones push');
            return;
        }

        if (Notification.permission === 'granted') {
            // Already granted, show a test notification
            this.sendNotification('Notificaciones activas ✅', 'Recibirás alertas de oportunidades HIGH.');
            return;
        }

        if (Notification.permission === 'denied') {
            alert('Las notificaciones están bloqueadas. Habilitá los permisos en la configuración del navegador.');
            return;
        }

        // Request permission
        const permission = await Notification.requestPermission();
        if (permission === 'granted') {
            this.updateNotificationButton(true);
            this.sendNotification('Notificaciones activadas 🔔', 'Te avisaremos cuando detectemos oportunidades importantes.');
        }
    }

    updateNotificationButton(enabled) {
        const btn = document.getElementById('notification-btn');
        if (enabled) {
            btn.classList.add('active');
            btn.title = 'Notificaciones activas';
        } else {
            btn.classList.remove('active');
            btn.title = 'Activar notificaciones';
        }
    }

    sendNotification(title, body) {
        if (Notification.permission !== 'granted') return;

        const notification = new Notification(title, {
            body: body,
            icon: '📊',
            tag: 'wallstreet-alert',
            requireInteraction: false
        });

        notification.onclick = () => {
            window.focus();
            notification.close();
        };

        // Auto-close after 5 seconds
        setTimeout(() => notification.close(), 5000);
    }

    checkHighPriorityOpportunities() {
        if (!this.opportunities || Notification.permission !== 'granted') return;

        const highPriority = this.opportunities.filter(o => o.priority === 'HIGH' && o.score > 85);

        if (highPriority.length > 0) {
            const top = highPriority[0];
            this.sendNotification(
                `🚨 ${top.title}`,
                `${top.action} - Score: ${Math.round(top.score)}`
            );
        }
    }

    handleAIInputKeypress(event) {
        if (event.key === 'Enter') {
            this.sendAIMessage();
        }
    }

    formatDate(dateString) {
        const date = new Date(dateString);
        return date.toLocaleDateString('es-AR');
    }

    formatDateTime(dateString) {
        const date = new Date(dateString);
        return date.toLocaleString('es-AR', {
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit'
        });
    }
}

// Initialize app when DOM is ready
let app;
document.addEventListener('DOMContentLoaded', () => {
    app = new WallstreetApp();
});
