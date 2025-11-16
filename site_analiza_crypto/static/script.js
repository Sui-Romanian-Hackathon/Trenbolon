let currentData = null;
let currentChart = null;
let currentModel = 'GBM';

document.addEventListener('DOMContentLoaded', function() {
    const searchInput = document.getElementById('searchInput');
    const searchBtn = document.getElementById('searchBtn');
    const searchResults = document.getElementById('searchResults');
    
    searchInput.addEventListener('input', debounce(searchCoins, 300));
    searchBtn.addEventListener('click', () => searchCoins());
    searchInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') searchCoins();
    });
    
    setupTabs();
    setupModelTabs();
});

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

async function searchCoins() {
    const query = document.getElementById('searchInput').value.trim();
    const searchResults = document.getElementById('searchResults');
    
    if (query.length < 2) {
        searchResults.innerHTML = '';
        return;
    }
    
    try {
        const response = await fetch(`/api/search?q=${encodeURIComponent(query)}`);
        const coins = await response.json();
        
        if (coins.length === 0) {
            searchResults.innerHTML = '<p style="padding: 15px; color: #666;">Nu s-au găsit rezultate</p>';
            return;
        }
        
        searchResults.innerHTML = coins.map(coin => `
            <div class="search-result-item" onclick="analyzeCoin('${coin.id}', '${coin.name}')">
                <img src="${coin.logo}" alt="${coin.name}" class="coin-logo">
                <div class="coin-details">
                    <div><strong>${coin.name}</strong></div>
                    <div class="coin-symbol">${coin.symbol}</div>
                </div>
                ${coin.market_cap_rank ? `<div style="color: #666;">#${coin.market_cap_rank}</div>` : ''}
            </div>
        `).join('');
    } catch (error) {
        console.error('Search error:', error);
        searchResults.innerHTML = '<p style="padding: 15px; color: red;">Eroare la căutare</p>';
    }
}

async function analyzeCoin(coinId, coinName) {
    document.getElementById('searchResults').innerHTML = '';
    document.getElementById('loadingSection').style.display = 'block';
    document.getElementById('resultsSection').style.display = 'none';
    
    try {
        const response = await fetch('/api/analyze', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                coin_id: coinId,
                coin_name: coinName,
                n_simulations: 5000
            })
        });
        
        const data = await response.json();
        
        if (data.error) {
            alert('Eroare: ' + data.error);
            document.getElementById('loadingSection').style.display = 'none';
            return;
        }
        
        currentData = data;
        displayResults(data);
        
        document.getElementById('loadingSection').style.display = 'none';
        document.getElementById('resultsSection').style.display = 'block';
        
    } catch (error) {
        console.error('Analysis error:', error);
        alert('Eroare la analiză: ' + error.message);
        document.getElementById('loadingSection').style.display = 'none';
    }
}

function displayResults(data) {
    document.getElementById('coinName').textContent = data.coin_name;
    document.getElementById('timestamp').textContent = `Analizat la: ${data.timestamp}`;
    document.getElementById('finalScore').textContent = data.final_score.toFixed(2);
    document.getElementById('rating').textContent = data.rating;
    document.getElementById('recommendationBox').textContent = data.recommendation;
    
    document.getElementById('mcScore').textContent = data.monte_carlo_score.toFixed(2);
    document.getElementById('techScore').textContent = data.technical_score.toFixed(2);
    document.getElementById('sponsorScore').textContent = data.sponsor_score.toFixed(2);
    document.getElementById('forumScore').textContent = data.forum_score.toFixed(2);
    
    displayMonteCarloResults(data.monte_carlo, currentModel);
    displayTechnicalResults(data.technical);
    displaySponsorResults(data.sponsor_data);
    displayForumResults(data.forum_data);
}

function displayMonteCarloResults(mcData, modelName) {
    const modelData = mcData[modelName];
    
    if (!modelData) return;
    
    updateChart(modelData.paths, modelName);
    
    const metricsContainer = document.getElementById('mcMetrics');
    const metrics = modelData.metrics;
    
    metricsContainer.innerHTML = `
        <div class="metric-card">
            <div class="metric-label">Preț Inițial</div>
            <div class="metric-value">$${metrics.initial_price.toFixed(2)}</div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Preț Mediu Final</div>
            <div class="metric-value">$${metrics.mean_final_price.toFixed(2)}</div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Return Așteptat</div>
            <div class="metric-value">${(metrics.expected_return * 100).toFixed(2)}<span class="metric-unit">%</span></div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Probabilitate Profit</div>
            <div class="metric-value">${(metrics.prob_profit * 100).toFixed(1)}<span class="metric-unit">%</span></div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Probabilitate Dublare</div>
            <div class="metric-value">${(metrics.prob_double * 100).toFixed(1)}<span class="metric-unit">%</span></div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Probabilitate Înjumătățire</div>
            <div class="metric-value">${(metrics.prob_halve * 100).toFixed(1)}<span class="metric-unit">%</span></div>
        </div>
        <div class="metric-card">
            <div class="metric-label">VaR 95%</div>
            <div class="metric-value">${(metrics.var_95_percent * 100).toFixed(2)}<span class="metric-unit">%</span></div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Sharpe Ratio</div>
            <div class="metric-value">${metrics.avg_sharpe_ratio.toFixed(3)}</div>
        </div>
    `;
    
    if (currentData.calibration) {
        const calib = currentData.calibration;
        document.getElementById('calibrationInfo').innerHTML = `
            <h4>🔧 Parametri Calibrați</h4>
            <div class="metrics-grid">
                <div class="metric-card">
                    <div class="metric-label">Drift (μ)</div>
                    <div class="metric-value">${(calib.mu * 100).toFixed(4)}<span class="metric-unit">%</span></div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">Volatilitate Anuală</div>
                    <div class="metric-value">${calib.annual_volatility.toFixed(2)}<span class="metric-unit">%</span></div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">t-Student DF</div>
                    <div class="metric-value">${calib.student_t_df.toFixed(2)}</div>
                </div>
            </div>
        `;
    }
}

function displayTechnicalResults(technical) {
    const container = document.getElementById('technicalMetrics');
    container.innerHTML = `
        <div class="metric-card">
            <div class="metric-label">Volatilitate</div>
            <div class="metric-value">${technical.volatility.toFixed(2)}<span class="metric-unit">%</span></div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Max Drawdown</div>
            <div class="metric-value">${technical.max_drawdown.toFixed(2)}<span class="metric-unit">%</span></div>
        </div>
        <div class="metric-card">
            <div class="metric-label">DD Duration</div>
            <div class="metric-value">${technical.dd_duration}<span class="metric-unit"> zile</span></div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Sharpe Ratio</div>
            <div class="metric-value">${technical.sharpe_ratio.toFixed(3)}</div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Win Rate</div>
            <div class="metric-value">${technical.win_rate.toFixed(2)}<span class="metric-unit">%</span></div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Value at Risk</div>
            <div class="metric-value">${technical.var.toFixed(2)}<span class="metric-unit">%</span></div>
        </div>
    `;
}

function displaySponsorResults(sponsorData) {
    if (!sponsorData) return;
    
    const statsContainer = document.getElementById('sponsorStats');
    const ghActivity = sponsorData.github_activity || {};
    
    statsContainer.innerHTML = `
        <div class="sponsor-stat-card">
            <div class="sponsor-stat-label">Scor Total Sponsori</div>
            <div class="sponsor-stat-value">${sponsorData.score.toFixed(0)}/100</div>
        </div>
        <div class="sponsor-stat-card">
            <div class="sponsor-stat-label">Total Urmăritori</div>
            <div class="sponsor-stat-value">${formatNumber(sponsorData.total_followers)}</div>
        </div>
        <div class="sponsor-stat-card">
            <div class="sponsor-stat-label">Sponsori Activi</div>
            <div class="sponsor-stat-value">${sponsorData.sponsors.length}</div>
        </div>
        ${ghActivity.stars ? `
        <div class="sponsor-stat-card">
            <div class="sponsor-stat-label">GitHub Stars</div>
            <div class="sponsor-stat-value">${formatNumber(ghActivity.stars)}</div>
        </div>
        ` : ''}
    `;
    
    const topSponsorsContainer = document.getElementById('topSponsors');
    const top3Sponsors = sponsorData.sponsors.slice(0, 3);
    
    if (top3Sponsors.length > 0) {
        topSponsorsContainer.innerHTML = `
            <h4>🏆 Top 3 Sponsori</h4>
            ${top3Sponsors.map((sponsor, index) => {
                let details = '';
                if (sponsor.followers) details = `${formatNumber(sponsor.followers)} urmăritori`;
                else if (sponsor.members) details = `${formatNumber(sponsor.members)} membri`;
                else if (sponsor.subscribers) details = `${formatNumber(sponsor.subscribers)} abonați`;
                else if (sponsor.stars) details = `⭐ ${formatNumber(sponsor.stars)} stars`;
                else if (sponsor.count) details = `${sponsor.count} repo-uri`;
                else if (sponsor.rank) details = `Rank #${sponsor.rank}`;
                
                return `
                    <div class="top-sponsor-item">
                        <div class="sponsor-rank">#${index + 1}</div>
                        <div class="sponsor-info">
                            <div class="sponsor-name">${sponsor.name}</div>
                            ${details ? `<div class="sponsor-details">${details}</div>` : ''}
                        </div>
                        <div class="sponsor-score-badge">${sponsor.score} puncte</div>
                    </div>
                `;
            }).join('')}
        `;
    }
    
    const sponsorsListContainer = document.getElementById('sponsorsList');
    sponsorsListContainer.innerHTML = sponsorData.sponsors.map(sponsor => {
        let details = '';
        if (sponsor.followers) details = `👥 ${formatNumber(sponsor.followers)} urmăritori`;
        else if (sponsor.members) details = `👥 ${formatNumber(sponsor.members)} membri`;
        else if (sponsor.subscribers) details = `👥 ${formatNumber(sponsor.subscribers)} abonați`;
        else if (sponsor.stars && sponsor.forks) details = `⭐ ${formatNumber(sponsor.stars)} stars • 🍴 ${formatNumber(sponsor.forks)} forks`;
        else if (sponsor.stars) details = `⭐ ${formatNumber(sponsor.stars)} stars`;
        else if (sponsor.count) details = `📦 ${sponsor.count} repo-uri`;
        else if (sponsor.rank) details = `🏆 Market Cap Rank #${sponsor.rank}`;
        
        return `
            <div class="sponsor-card">
                <div class="sponsor-type">${sponsor.type}</div>
                <div class="sponsor-name">${sponsor.name}</div>
                ${details ? `<div class="sponsor-details" style="margin-top: 5px;">${details}</div>` : ''}
                ${sponsor.url ? `<a href="${sponsor.url}" target="_blank" class="sponsor-link" style="display: block; margin-top: 10px;">Vizitează →</a>` : ''}
                <div style="margin-top: 10px; font-weight: bold; color: #3b82f6;">${sponsor.score} puncte</div>
            </div>
        `;
    }).join('');
}

function displayForumResults(forumData) {
    if (!forumData) return;
    
    const statsContainer = document.getElementById('forumStats');
    statsContainer.innerHTML = `
        <div class="forum-stat-card">
            <div class="forum-stat-label">Scor Forum</div>
            <div class="forum-stat-value">${forumData.score.toFixed(0)}/100</div>
        </div>
        <div class="forum-stat-card">
            <div class="forum-stat-label">Discuții Analizate</div>
            <div class="forum-stat-value">${forumData.total_discussions}</div>
        </div>
        <div class="forum-stat-card">
            <div class="forum-stat-label">Scor Sentiment</div>
            <div class="forum-stat-value">${forumData.sentiment_score.toFixed(0)}/100</div>
        </div>
        <div class="forum-stat-card">
            <div class="forum-stat-label">Scor Conversație</div>
            <div class="forum-stat-value">${forumData.conversation_score.toFixed(0)}/100</div>
        </div>
    `;
    
    const sentiment = forumData.sentiment;
    const total = sentiment.pozitiv + sentiment.negativ + sentiment.neutru;
    
    const sentimentChartContainer = document.getElementById('sentimentChart');
    sentimentChartContainer.innerHTML = `
        <h4 style="margin-bottom: 20px;">📊 Distribuție Sentiment</h4>
        <div class="sentiment-bars">
            <div class="sentiment-bar-item">
                <div class="sentiment-bar-header">
                    <span class="sentiment-label">✅ Pozitiv</span>
                    <span class="sentiment-count">${sentiment.pozitiv} discuții (${((sentiment.pozitiv/total)*100).toFixed(1)}%)</span>
                </div>
                <div class="sentiment-bar-bg">
                    <div class="sentiment-bar-fill sentiment-pozitiv" style="width: ${(sentiment.pozitiv/total)*100}%">
                        ${sentiment.pozitiv > 0 ? ((sentiment.pozitiv/total)*100).toFixed(1) + '%' : ''}
                    </div>
                </div>
            </div>
            <div class="sentiment-bar-item">
                <div class="sentiment-bar-header">
                    <span class="sentiment-label">❌ Negativ</span>
                    <span class="sentiment-count">${sentiment.negativ} discuții (${((sentiment.negativ/total)*100).toFixed(1)}%)</span>
                </div>
                <div class="sentiment-bar-bg">
                    <div class="sentiment-bar-fill sentiment-negativ" style="width: ${(sentiment.negativ/total)*100}%">
                        ${sentiment.negativ > 0 ? ((sentiment.negativ/total)*100).toFixed(1) + '%' : ''}
                    </div>
                </div>
            </div>
            <div class="sentiment-bar-item">
                <div class="sentiment-bar-header">
                    <span class="sentiment-label">➖ Neutru</span>
                    <span class="sentiment-count">${sentiment.neutru} discuții (${((sentiment.neutru/total)*100).toFixed(1)}%)</span>
                </div>
                <div class="sentiment-bar-bg">
                    <div class="sentiment-bar-fill sentiment-neutru" style="width: ${(sentiment.neutru/total)*100}%">
                        ${sentiment.neutru > 0 ? ((sentiment.neutru/total)*100).toFixed(1) + '%' : ''}
                    </div>
                </div>
            </div>
        </div>
    `;
}

function updateChart(paths, modelName) {
    const ctx = document.getElementById('mcChart').getContext('2d');
    
    if (currentChart) {
        currentChart.destroy();
    }
    
    const labels = Array.from({length: paths[0].length}, (_, i) => i);
    
    const datasets = paths.map((path, i) => ({
        data: path,
        borderColor: `rgba(102, 126, 234, ${0.1 + (i / paths.length) * 0.4})`,
        borderWidth: 1,
        pointRadius: 0,
        fill: false,
        tension: 0.1
    }));
    
    currentChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: datasets
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            aspectRatio: 2,
            plugins: {
                legend: {
                    display: false
                },
                title: {
                    display: true,
                    text: `${modelName} - ${paths.length} Simulări`,
                    font: {
                        size: 16
                    }
                }
            },
            scales: {
                x: {
                    title: {
                        display: true,
                        text: 'Zile'
                    },
                    ticks: {
                        maxTicksLimit: 12
                    }
                },
                y: {
                    title: {
                        display: true,
                        text: 'Preț ($)'
                    }
                }
            }
        }
    });
}

function setupTabs() {
    const tabButtons = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    
    tabButtons.forEach(button => {
        button.addEventListener('click', () => {
            const tabName = button.dataset.tab;
            
            tabButtons.forEach(btn => btn.classList.remove('active'));
            tabContents.forEach(content => content.classList.remove('active'));
            
            button.classList.add('active');
            document.getElementById(tabName).classList.add('active');
        });
    });
}

function setupModelTabs() {
    const modelButtons = document.querySelectorAll('.model-btn');
    
    modelButtons.forEach(button => {
        button.addEventListener('click', () => {
            const modelName = button.dataset.model;
            currentModel = modelName;
            
            modelButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');
            
            if (currentData && currentData.monte_carlo) {
                displayMonteCarloResults(currentData.monte_carlo, modelName);
            }
        });
    });
}

function formatNumber(num) {
    if (num >= 1000000) {
        return (num / 1000000).toFixed(1) + 'M';
    } else if (num >= 1000) {
        return (num / 1000).toFixed(1) + 'K';
    }
    return num.toString();
}
