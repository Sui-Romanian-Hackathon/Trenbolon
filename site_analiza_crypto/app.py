from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import sys
import os
import json
import numpy as np
import pandas as pd
from datetime import datetime
import traceback

try:
    from crypto_ultra_realistic_mc import (
        UltraRealisticCryptoAnalyzer,
        CoinGeckoFetcher
    )
except ImportError:
    print("❌ ERROR: Could not import crypto_ultra_realistic_mc.py")
    print("   Make sure crypto_ultra_realistic_mc.py is in the same directory as app.py")
    sys.exit(1)

app = Flask(
    __name__,
    static_folder='static',
    template_folder='templates'
)
CORS(app)

COINGECKO_API_KEY = "CG-pBuWDrH6xKt2rFKHwEQDiHMb"
# Forum API Key not needed anymore - using Reddit's public JSON API

fetcher = CoinGeckoFetcher(COINGECKO_API_KEY)


def numpy_to_python(obj):
    if isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, pd.Series):
        return obj.tolist()
    elif isinstance(obj, pd.DataFrame):
        return obj.to_dict('records')
    elif isinstance(obj, dict):
        return {key: numpy_to_python(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [numpy_to_python(item) for item in obj]
    return obj


def serialize_analysis_results(results):
    if results is None:
        return None

    serialized = {}
    serialized['coin_name'] = results.get('coin_name')
    serialized['coin_id'] = results.get('coin_id')
    serialized['timestamp'] = results.get('timestamp')
    serialized['final_score'] = float(results.get('final_score', 0))
    serialized['rating'] = results.get('rating')
    serialized['recommendation'] = results.get('recommendation')
    serialized['monte_carlo_score'] = float(results.get('monte_carlo_score', 0))
    serialized['technical_score'] = float(results.get('technical_score', 0))
    serialized['sponsor_score'] = float(results.get('sponsor_score', 0))
    serialized['forum_score'] = float(results.get('forum_score', 0))

    if 'sponsor_data' in results:
        sponsor_data = results['sponsor_data']
        serialized['sponsor_data'] = {
            'score': float(sponsor_data.get('score', 0)),
            'total_followers': int(sponsor_data.get('total_followers', 0)),
            'sponsors': [],
            'github_activity': {}
        }
        
        if 'github_activity' in sponsor_data:
            gh = sponsor_data['github_activity']
            serialized['sponsor_data']['github_activity'] = {
                'stars': int(gh.get('stars', 0)),
                'forks': int(gh.get('forks', 0)),
                'subscribers': int(gh.get('subscribers', 0)),
                'total_issues': int(gh.get('total_issues', 0)),
                'closed_issues': int(gh.get('closed_issues', 0))
            }
        
        for sponsor in sponsor_data.get('sponsors', []):
            sponsor_info = {
                'name': sponsor.get('name', ''),
                'type': sponsor.get('type', ''),
                'score': float(sponsor.get('score', 0)),
                'url': sponsor.get('url', '')
            }
            if 'followers' in sponsor:
                sponsor_info['followers'] = int(sponsor['followers'])
            if 'members' in sponsor:
                sponsor_info['members'] = int(sponsor['members'])
            if 'subscribers' in sponsor:
                sponsor_info['subscribers'] = int(sponsor['subscribers'])
            if 'active_48h' in sponsor:
                sponsor_info['active_48h'] = int(sponsor['active_48h'])
            if 'count' in sponsor:
                sponsor_info['count'] = int(sponsor['count'])
            if 'stars' in sponsor:
                sponsor_info['stars'] = int(sponsor['stars'])
            if 'forks' in sponsor:
                sponsor_info['forks'] = int(sponsor['forks'])
            if 'rank' in sponsor:
                sponsor_info['rank'] = int(sponsor['rank'])
            serialized['sponsor_data']['sponsors'].append(sponsor_info)
    
    if 'forum_data' in results:
        forum_data = results['forum_data']
        serialized['forum_data'] = {
            'score': float(forum_data.get('score', 0)),
            'total_discussions': int(forum_data.get('total_discussions', 0)),
            'sentiment_score': float(forum_data.get('sentiment_score', 0)),
            'conversation_score': float(forum_data.get('conversation_score', 0)),
            'sentiment': {
                'pozitiv': int(forum_data.get('sentiment', {}).get('pozitiv', 0)),
                'negativ': int(forum_data.get('sentiment', {}).get('negativ', 0)),
                'neutru': int(forum_data.get('sentiment', {}).get('neutru', 0))
            }
        }

    if 'technical' in results:
        tech = results['technical']
        serialized['technical'] = {
            'volatility': float(tech.get('volatility', 0)),
            'max_drawdown': float(tech.get('max_drawdown', 0)),
            'sharpe_ratio': float(tech.get('sharpe_ratio', 0)),
            'win_rate': float(tech.get('win_rate', 0)),
            'var': float(tech.get('var', 0)),
            'dd_duration': int(tech.get('dd_duration', 0))
        }

    if 'monte_carlo' in results:
        mc = results['monte_carlo']
        serialized['monte_carlo'] = {}

        for model_name in ['GBM', 't-Student', 'Jump-Diffusion']:
            if model_name in mc:
                model_data = mc[model_name]
                paths = model_data.get('paths', [])
                if isinstance(paths, np.ndarray) and len(paths) > 0:
                    num_paths = min(50, len(paths))
                    sampled_indices = np.linspace(0, len(paths) - 1, num_paths, dtype=int)
                    sampled_paths = paths[sampled_indices].tolist()
                else:
                    sampled_paths = []

                metrics = model_data.get('metrics', {})

                serialized['monte_carlo'][model_name] = {
                    'paths': sampled_paths,
                    'metrics': {
                        'initial_price': float(metrics.get('initial_price', 0)),
                        'mean_final_price': float(metrics.get('mean_final_price', 0)),
                        'median_final_price': float(metrics.get('median_final_price', 0)),
                        'expected_return': float(metrics.get('expected_return', 0)),
                        'return_volatility': float(metrics.get('return_volatility', 0)),
                        'prob_profit': float(metrics.get('prob_profit', 0)),
                        'prob_loss': float(metrics.get('prob_loss', 0)),
                        'prob_double': float(metrics.get('prob_double', 0)),
                        'prob_halve': float(metrics.get('prob_halve', 0)),
                        'avg_max_drawdown': float(metrics.get('avg_max_drawdown', 0)),
                        'worst_drawdown': float(metrics.get('worst_drawdown', 0)),
                        'var_95_percent': float(metrics.get('var_95_percent', 0)),
                        'var_99_percent': float(metrics.get('var_99_percent', 0)),
                        'cvar_95_percent': float(metrics.get('cvar_95_percent', 0)),
                        'avg_sharpe_ratio': float(metrics.get('avg_sharpe_ratio', 0)),
                        'avg_sortino_ratio': float(metrics.get('avg_sortino_ratio', 0)),
                        'skewness': float(metrics.get('skewness', 0)),
                        'kurtosis': float(metrics.get('kurtosis', 0))
                    }
                }

        if 'calibration_params' in mc:
            calib = mc['calibration_params']
            serialized['calibration'] = {
                'mu': float(calib.get('mu', 0)),
                'sigma': float(calib.get('sigma', 0)),
                'annual_volatility': float(calib.get('sigma', 0) * np.sqrt(252) * 100),
                'garch_valid': calib.get('garch', {}).get('valid', False),
                'jumps_valid': calib.get('jumps', {}).get('valid', False),
                'student_t_df': float(calib.get('student_t', {}).get('df', 5)),
                'student_t_valid': calib.get('student_t', {}).get('valid', False)
            }

    if 'historical_data' in results:
        df = results['historical_data']
        if isinstance(df, pd.DataFrame) and not df.empty:
            serialized['historical_data'] = {
                'dates': df['Date'].dt.strftime('%Y-%m-%d').tolist(),
                'prices': df['Close'].tolist()
            }

    return serialized


@app.route('/')
def index():
    return send_from_directory('templates', 'index.html')


@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0'
    })


@app.route('/api/search', methods=['GET'])
def search_coins():
    query = request.args.get('q', '').strip()

    if not query or len(query) < 2:
        return jsonify([])

    try:
        import requests
        response = requests.get(
            "https://api.coingecko.com/api/v3/search",
            params={'query': query},
            headers={
                'accept': 'application/json',
                'x-cg-demo-api-key': COINGECKO_API_KEY
            }
        )

        if response.status_code == 200:
            data = response.json()
            coins = data.get('coins', [])[:10]

            results = []
            for coin in coins:
                results.append({
                    'id': coin.get('id'),
                    'name': coin.get('name'),
                    'symbol': coin.get('symbol', '').upper(),
                    'logo': coin.get('large') or coin.get('thumb'),
                    'market_cap_rank': coin.get('market_cap_rank')
                })

            return jsonify(results)
        else:
            return jsonify({'error': 'Search failed'}), 500

    except Exception as e:
        print(f"Search error: {str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/analyze', methods=['POST'])
def analyze_coin():
    try:
        data = request.get_json()

        if not data or 'coin_id' not in data:
            return jsonify({'error': 'Missing coin_id in request'}), 400

        coin_id = data['coin_id']
        coin_name = data.get('coin_name', coin_id)
        n_simulations = data.get('n_simulations', 5000)
        n_simulations = max(1000, min(n_simulations, 20000))

        print("\n" + "=" * 80)
        print(f"🔍 Starting analysis for: {coin_name} ({coin_id})")
        print(f"   Simulations: {n_simulations:,}")
        print("=" * 80 + "\n")

        analyzer = UltraRealisticCryptoAnalyzer(
            COINGECKO_API_KEY,
            None,  # Forum API key not needed - using Reddit's public JSON API
            n_simulations=n_simulations
        )

        results = analyzer.analyze_complete(coin_name)

        if results is None:
            return jsonify({'error': 'Analysis failed - no data available'}), 500

        serialized_results = serialize_analysis_results(results)

        print("\n✅ Analysis completed successfully!")
        print(f"   Final Score: {serialized_results['final_score']:.2f}/100\n")

        return jsonify(serialized_results)

    except Exception as e:
        error_msg = str(e)
        error_trace = traceback.format_exc()

        print("\n❌ ERROR during analysis:")
        print(error_trace)

        return jsonify({
            'error': error_msg,
            'traceback': error_trace
        }), 500


@app.route('/static/<path:path>')
def serve_static(path):
    return send_from_directory('static', path)


@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Not found'}), 404


@app.errorhandler(500)
def internal_error(e):
    return jsonify({'error': 'Internal server error'}), 500


if __name__ == '__main__':
    print("\n" + "=" * 80)
    print("🚀 CRYPTO MONTE CARLO ANALYZER - Flask API Server")
    print("=" * 80)
    print("\nServer Configuration:")
    print("  • Host: 0.0.0.0")
    print("  • Port: 5000")
    print("  • Debug Mode: True")
    print("  • CORS: Enabled")
    print("\nAPI Endpoints:")
    print("  • GET  /api/health          - Health check")
    print("  • GET  /api/search?q=...    - Search coins")
    print("  • POST /api/analyze         - Analyze coin")
    print("\nFrontend:")
    print("  • http://localhost:5000/")
    print("=" * 80 + "\n")

    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True,
        threaded=True
    )
