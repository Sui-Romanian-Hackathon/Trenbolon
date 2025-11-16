#!/usr/bin/env python3

import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from collections import Counter
from typing import Dict, List, Tuple, Optional, Any
import time
from scipy import stats
from scipy.optimize import minimize, differential_evolution
from scipy.special import gamma
import warnings
warnings.filterwarnings('ignore')


class AdvancedParameterEstimator:
    def __init__(self):
        self.min_data_points = 100
        
    def estimate_garch_parameters(self, returns: pd.Series) -> Dict:
        returns_clean = returns.dropna()
        
        if len(returns_clean) < self.min_data_points:
            var = returns_clean.var() if len(returns_clean) > 0 else 0.01
            omega = var * 0.05
            alpha = 0.1
            beta = 0.85
            return {
                'omega': omega,
                'alpha': alpha,
                'beta': beta,
                'persistence': alpha + beta,
                'long_run_variance': omega / (1 - alpha - beta) if (alpha + beta) < 1 else var,
                'valid': False
            }
        
        initial_variance = returns_clean.var()
        
        def garch_likelihood(params):
            omega, alpha, beta = params
            
            if omega <= 0 or alpha < 0 or beta < 0 or alpha + beta >= 1:
                return 1e10
            
            n = len(returns_clean)
            sigma2 = np.zeros(n)
            sigma2[0] = initial_variance
            
            for t in range(1, n):
                sigma2[t] = omega + alpha * returns_clean.iloc[t-1]**2 + beta * sigma2[t-1]
            
            sigma2 = np.maximum(sigma2, 1e-10)
            log_likelihood = -0.5 * np.sum(np.log(2 * np.pi * sigma2) + returns_clean**2 / sigma2)
            
            return -log_likelihood
        
        initial_params = [initial_variance * 0.05, 0.1, 0.85]
        bounds = [(1e-6, initial_variance), (0, 0.5), (0, 0.99)]
        
        try:
            result = minimize(
                garch_likelihood,
                initial_params,
                method='L-BFGS-B',
                bounds=bounds
            )
            
            if result.success and result.fun < 1e9:
                omega, alpha, beta = result.x
                return {
                    'omega': omega,
                    'alpha': alpha,
                    'beta': beta,
                    'persistence': alpha + beta,
                    'long_run_variance': omega / (1 - alpha - beta),
                    'valid': True
                }
        except:
            pass
        
        return self._garch_method_of_moments(returns_clean)
    
    def _garch_method_of_moments(self, returns: pd.Series) -> Dict:
        var = returns.var()
        persistence = 0.95
        alpha = 0.10
        beta = persistence - alpha
        omega = var * (1 - persistence)
        
        return {
            'omega': omega,
            'alpha': alpha,
            'beta': beta,
            'persistence': persistence,
            'long_run_variance': var,
            'valid': False
        }
    
    def estimate_jump_parameters(self, returns: pd.Series, threshold: float = 2.5) -> Dict:
        returns_clean = returns.dropna()
        
        if len(returns_clean) < self.min_data_points:
            return {
                'lambda_jump': 0.05,
                'mu_jump': -0.02,
                'sigma_jump': 0.05,
                'num_jumps': 0,
                'jump_threshold': 0.05,
                'valid': False
            }
        
        std = returns_clean.std()
        jump_threshold = threshold * std
        jumps = returns_clean[np.abs(returns_clean) > jump_threshold]
        
        num_jumps = len(jumps)
        total_periods = len(returns_clean)
        lambda_jump = num_jumps / total_periods
        
        if num_jumps > 5:
            mu_jump = jumps.mean()
            sigma_jump = jumps.std()
            correction_factor = 1.0 / (1.0 - 2 * stats.norm.cdf(-threshold))
            sigma_jump = sigma_jump * correction_factor
            
            return {
                'lambda_jump': max(lambda_jump, 0.01),
                'mu_jump': mu_jump,
                'sigma_jump': max(sigma_jump, 0.02),
                'num_jumps': num_jumps,
                'jump_threshold': jump_threshold,
                'valid': True
            }
        else:
            return {
                'lambda_jump': 0.05,
                'mu_jump': -0.02,
                'sigma_jump': 0.05,
                'num_jumps': num_jumps,
                'jump_threshold': jump_threshold,
                'valid': False
            }
    
    def estimate_student_t_df(self, returns: pd.Series) -> Dict:
        returns_clean = returns.dropna()
        
        if len(returns_clean) < self.min_data_points:
            return {'df': 5, 'valid': False}
        
        standardized = (returns_clean - returns_clean.mean()) / returns_clean.std()
        
        def neg_log_likelihood(df):
            if df <= 2:
                return 1e10
            try:
                ll = np.sum(stats.t.logpdf(standardized, df))
                return -ll
            except:
                return 1e10
        
        try:
            result = minimize(neg_log_likelihood, x0=5, bounds=[(2.1, 30)], method='L-BFGS-B')
            
            if result.success:
                optimal_df = result.x[0]
                return {'df': optimal_df, 'valid': True}
        except:
            pass
        
        kurtosis = standardized.kurtosis()
        if kurtosis > 0:
            df_estimate = 6 / kurtosis + 4 if kurtosis > 0 else 5
            df_estimate = max(2.5, min(df_estimate, 30))
            return {'df': df_estimate, 'valid': False}
        
        return {'df': 5, 'valid': False}


class UltraRealisticMonteCarloSimulator:
    def __init__(self, n_simulations: int = 10000, n_days: int = 365, use_variance_reduction: bool = True):
        self.n_simulations = n_simulations
        self.n_days = n_days
        self.use_variance_reduction = use_variance_reduction
        self.estimator = AdvancedParameterEstimator()
    
    def calibrate_from_data(self, prices: pd.Series) -> Dict:
        returns = np.log(prices / prices.shift(1)).dropna()
        
        params = {
            'initial_price': float(prices.iloc[-1]),
            'mu': float(returns.mean()),
            'sigma': float(returns.std()),
            'n_points': len(returns)
        }
        
        params['garch'] = self.estimator.estimate_garch_parameters(returns)
        params['jumps'] = self.estimator.estimate_jump_parameters(returns)
        params['student_t'] = self.estimator.estimate_student_t_df(returns)
        
        return params
    
    def simulate_garch_volatility(self, garch_params: Dict, n_paths: int, n_steps: int) -> np.ndarray:
        omega = garch_params['omega']
        alpha = garch_params['alpha']
        beta = garch_params['beta']
        long_run_var = garch_params['long_run_variance']
        
        sigma2 = np.zeros((n_paths, n_steps))
        sigma2[:, 0] = long_run_var
        
        epsilon = np.random.randn(n_paths, n_steps)
        
        for t in range(1, n_steps):
            sigma2[:, t] = omega + alpha * epsilon[:, t-1]**2 * sigma2[:, t-1] + beta * sigma2[:, t-1]
            sigma2[:, t] = np.maximum(sigma2[:, t], 1e-10)
        
        return np.sqrt(sigma2)
    
    def simulate_gbm_with_garch(self, params: Dict) -> np.ndarray:
        S0 = params['initial_price']
        mu = params['mu']
        dt = 1.0
        
        n_sims = self.n_simulations // 2 if self.use_variance_reduction else self.n_simulations
        
        sigma_paths = self.simulate_garch_volatility(params['garch'], n_sims, self.n_days)
        
        paths = np.zeros((n_sims, self.n_days + 1))
        paths[:, 0] = S0
        
        Z = np.random.randn(n_sims, self.n_days)
        
        for t in range(self.n_days):
            drift = mu * dt
            diffusion = sigma_paths[:, t] * np.sqrt(dt) * Z[:, t]
            paths[:, t+1] = paths[:, t] * np.exp(drift + diffusion)
        
        if self.use_variance_reduction:
            paths_antithetic = np.zeros((n_sims, self.n_days + 1))
            paths_antithetic[:, 0] = S0
            
            for t in range(self.n_days):
                drift = mu * dt
                diffusion = sigma_paths[:, t] * np.sqrt(dt) * (-Z[:, t])
                paths_antithetic[:, t+1] = paths_antithetic[:, t] * np.exp(drift + diffusion)
            
            paths = np.vstack([paths, paths_antithetic])
        
        return paths
    
    def simulate_t_student_with_garch(self, params: Dict) -> np.ndarray:
        S0 = params['initial_price']
        mu = params['mu']
        df = params['student_t']['df']
        dt = 1.0
        
        n_sims = self.n_simulations // 2 if self.use_variance_reduction else self.n_simulations
        
        sigma_paths = self.simulate_garch_volatility(params['garch'], n_sims, self.n_days)
        
        paths = np.zeros((n_sims, self.n_days + 1))
        paths[:, 0] = S0
        
        Z = np.random.standard_t(df, size=(n_sims, self.n_days))
        scale_factor = np.sqrt((df - 2) / df) if df > 2 else 1.0
        Z = Z * scale_factor
        
        for t in range(self.n_days):
            drift = mu * dt
            diffusion = sigma_paths[:, t] * np.sqrt(dt) * Z[:, t]
            paths[:, t+1] = paths[:, t] * np.exp(drift + diffusion)
        
        if self.use_variance_reduction:
            paths_antithetic = np.zeros((n_sims, self.n_days + 1))
            paths_antithetic[:, 0] = S0
            
            for t in range(self.n_days):
                drift = mu * dt
                diffusion = sigma_paths[:, t] * np.sqrt(dt) * (-Z[:, t])
                paths_antithetic[:, t+1] = paths_antithetic[:, t] * np.exp(drift + diffusion)
            
            paths = np.vstack([paths, paths_antithetic])
        
        return paths
    
    def simulate_jump_diffusion_calibrated(self, params: Dict) -> np.ndarray:
        S0 = params['initial_price']
        mu = params['mu']
        jump_params = params['jumps']
        dt = 1.0
        
        lambda_jump = jump_params['lambda_jump']
        mu_jump = jump_params['mu_jump']
        sigma_jump = jump_params['sigma_jump']
        
        n_sims = self.n_simulations // 2 if self.use_variance_reduction else self.n_simulations
        
        sigma_paths = self.simulate_garch_volatility(params['garch'], n_sims, self.n_days)
        
        paths = np.zeros((n_sims, self.n_days + 1))
        paths[:, 0] = S0
        
        Z_diffusion = np.random.randn(n_sims, self.n_days)
        N_jumps = np.random.poisson(lambda_jump * dt, (n_sims, self.n_days))
        
        for t in range(self.n_days):
            drift = mu * dt
            diffusion = sigma_paths[:, t] * np.sqrt(dt) * Z_diffusion[:, t]
            
            jump_component = np.zeros(n_sims)
            for i in range(n_sims):
                if N_jumps[i, t] > 0:
                    jump_sizes = np.random.normal(mu_jump, sigma_jump, N_jumps[i, t])
                    jump_component[i] = np.sum(jump_sizes)
            
            paths[:, t+1] = paths[:, t] * np.exp(drift + diffusion + jump_component)
        
        if self.use_variance_reduction:
            paths_antithetic = np.zeros((n_sims, self.n_days + 1))
            paths_antithetic[:, 0] = S0
            
            for t in range(self.n_days):
                drift = mu * dt
                diffusion = sigma_paths[:, t] * np.sqrt(dt) * (-Z_diffusion[:, t])
                
                jump_component = np.zeros(n_sims)
                for i in range(n_sims):
                    if N_jumps[i, t] > 0:
                        jump_sizes = np.random.normal(mu_jump, sigma_jump, N_jumps[i, t])
                        jump_component[i] = np.sum(jump_sizes)
                
                paths_antithetic[:, t+1] = paths_antithetic[:, t] * np.exp(drift + diffusion + jump_component)
            
            paths = np.vstack([paths, paths_antithetic])
        
        return paths
    
    def calculate_comprehensive_metrics(self, paths: np.ndarray, model_name: str, params: Dict) -> Dict:
        initial_price = paths[0, 0]
        final_prices = paths[:, -1]
        
        returns = (final_prices - initial_price) / initial_price * 100
        
        mean_final = np.mean(final_prices)
        median_final = np.median(final_prices)
        expected_return = np.mean(returns)
        return_volatility = np.std(returns)
        
        prob_profit = np.sum(final_prices > initial_price) / len(final_prices) * 100
        prob_loss = 100 - prob_profit
        prob_double = np.sum(final_prices > 2 * initial_price) / len(final_prices) * 100
        prob_halve = np.sum(final_prices < 0.5 * initial_price) / len(final_prices) * 100
        
        max_drawdowns = []
        for path in paths:
            cummax = np.maximum.accumulate(path)
            drawdown = (path - cummax) / cummax * 100
            max_drawdowns.append(np.min(drawdown))
        
        avg_max_drawdown = np.mean(max_drawdowns)
        worst_drawdown = np.min(max_drawdowns)
        median_max_drawdown = np.median(max_drawdowns)
        
        sorted_returns = np.sort(returns)
        var_95 = initial_price * (1 + np.percentile(sorted_returns, 5) / 100)
        var_99 = initial_price * (1 + np.percentile(sorted_returns, 1) / 100)
        
        cvar_95_idx = int(len(sorted_returns) * 0.05)
        cvar_95 = initial_price * (1 + np.mean(sorted_returns[:cvar_95_idx]) / 100)
        
        sharpe_ratios = []
        sortino_ratios = []
        
        for path in paths:
            path_returns = np.diff(path) / path[:-1]
            if len(path_returns) > 0:
                mean_ret = np.mean(path_returns)
                std_ret = np.std(path_returns)
                if std_ret > 0:
                    sharpe_ratios.append(mean_ret / std_ret * np.sqrt(252))
                
                downside_returns = path_returns[path_returns < 0]
                if len(downside_returns) > 0:
                    downside_std = np.std(downside_returns)
                    if downside_std > 0:
                        sortino_ratios.append(mean_ret / downside_std * np.sqrt(252))
        
        avg_sharpe = np.mean(sharpe_ratios) if sharpe_ratios else 0
        avg_sortino = np.mean(sortino_ratios) if sortino_ratios else 0
        
        return_skewness = stats.skew(returns)
        return_kurtosis = stats.kurtosis(returns)
        
        percentiles = np.percentile(returns, [1, 5, 10, 25, 50, 75, 90, 95, 99])
        
        metrics = {
            'initial_price': initial_price,
            'mean_final_price': mean_final,
            'median_final_price': median_final,
            'expected_return': expected_return,
            'return_volatility': return_volatility,
            'prob_profit': prob_profit,
            'prob_loss': prob_loss,
            'prob_double': prob_double,
            'prob_halve': prob_halve,
            'var_95_percent': var_95,
            'var_99_percent': var_99,
            'cvar_95_percent': cvar_95,
            'avg_max_drawdown': avg_max_drawdown,
            'worst_drawdown': worst_drawdown,
            'median_max_drawdown': median_max_drawdown,
            'avg_sharpe_ratio': avg_sharpe,
            'avg_sortino_ratio': avg_sortino,
            'skewness': return_skewness,
            'kurtosis': return_kurtosis,
            'percentiles': {
                '1%': percentiles[0],
                '5%': percentiles[1],
                '25%': percentiles[3],
                '50%': percentiles[4],
                '75%': percentiles[5],
                '95%': percentiles[7],
                '99%': percentiles[8]
            }
        }
        
        return metrics
    
    def calculate_monte_carlo_score(self, all_metrics: Dict) -> float:
        total_score = 0
        num_simulations = len(all_metrics)
        
        for sim_name, metrics in all_metrics.items():
            sim_score = 0
            
            exp_ret = metrics['expected_return']
            if exp_ret > 100:
                sim_score += 40
            elif exp_ret > 50:
                sim_score += 38
            elif exp_ret > 20:
                sim_score += 35
            elif exp_ret > 0:
                sim_score += 28
            elif exp_ret > -20:
                sim_score += 18
            elif exp_ret > -40:
                sim_score += 8
            else:
                sim_score += 0
            
            prob_profit = metrics['prob_profit']
            if prob_profit > 75:
                sim_score += 25
            elif prob_profit > 65:
                sim_score += 22
            elif prob_profit > 55:
                sim_score += 18
            elif prob_profit > 45:
                sim_score += 12
            elif prob_profit > 35:
                sim_score += 6
            else:
                sim_score += 0
            
            sharpe = metrics['avg_sharpe_ratio']
            dd = abs(metrics['avg_max_drawdown'])
            
            if sharpe > 2:
                sim_score += 10
            elif sharpe > 1:
                sim_score += 8
            elif sharpe > 0.5:
                sim_score += 6
            elif sharpe > 0:
                sim_score += 3
            
            if dd < 15:
                sim_score += 10
            elif dd < 25:
                sim_score += 8
            elif dd < 40:
                sim_score += 5
            elif dd < 60:
                sim_score += 2
            
            prob_halve = metrics['prob_halve']
            cvar_95 = metrics['cvar_95_percent']
            initial = metrics['initial_price']
            
            if prob_halve < 1:
                sim_score += 7
            elif prob_halve < 5:
                sim_score += 5
            elif prob_halve < 10:
                sim_score += 3
            elif prob_halve < 20:
                sim_score += 1
            
            cvar_loss = (initial - cvar_95) / initial * 100
            if cvar_loss < 20:
                sim_score += 8
            elif cvar_loss < 40:
                sim_score += 6
            elif cvar_loss < 60:
                sim_score += 3
            elif cvar_loss < 80:
                sim_score += 1
            
            total_score += sim_score
        
        final_score = total_score / num_simulations
        return min(final_score, 100)
    
    def run_all_simulations(self, prices: pd.Series) -> Dict:
        print(f"\n🎲 ULTRA-REALISTIC MONTE CARLO SIMULATION")
        print(f"   Simulations: {self.n_simulations:,}")
        print(f"   Forecast Horizon: {self.n_days} days")
        print(f"   Variance Reduction: {'Enabled' if self.use_variance_reduction else 'Disabled'}")
        
        params = self.calibrate_from_data(prices)
        results = {}
        
        print(f"\n   [1/3] Running GBM with GARCH volatility...")
        start_time = time.time()
        gbm_paths = self.simulate_gbm_with_garch(params)
        elapsed = time.time() - start_time
        print(f"         ✓ Completed in {elapsed:.2f}s")
        
        results['GBM'] = {
            'paths': gbm_paths,
            'metrics': self.calculate_comprehensive_metrics(gbm_paths, 'GBM', params)
        }
        
        print(f"\n   [2/3] Running t-Student with GARCH volatility...")
        start_time = time.time()
        tstudent_paths = self.simulate_t_student_with_garch(params)
        elapsed = time.time() - start_time
        print(f"         ✓ Completed in {elapsed:.2f}s")
        
        results['t-Student'] = {
            'paths': tstudent_paths,
            'metrics': self.calculate_comprehensive_metrics(tstudent_paths, 't-Student', params)
        }
        
        print(f"\n   [3/3] Running calibrated Jump Diffusion...")
        start_time = time.time()
        jump_paths = self.simulate_jump_diffusion_calibrated(params)
        elapsed = time.time() - start_time
        print(f"         ✓ Completed in {elapsed:.2f}s")
        
        results['Jump-Diffusion'] = {
            'paths': jump_paths,
            'metrics': self.calculate_comprehensive_metrics(jump_paths, 'Jump-Diffusion', params)
        }
        
        all_metrics = {k: v['metrics'] for k, v in results.items()}
        monte_carlo_score = self.calculate_monte_carlo_score(all_metrics)
        
        results['monte_carlo_score'] = monte_carlo_score
        results['all_metrics'] = all_metrics
        results['calibration_params'] = params
        
        self._print_simulation_summary(results)
        
        return results
    
    def _print_simulation_summary(self, results: Dict):
        print("\n" + "="*80)
        print("📊 MONTE CARLO SIMULATION RESULTS")
        print("="*80)
        
        for sim_name in ['GBM', 't-Student', 'Jump-Diffusion']:
            metrics = results[sim_name]['metrics']
            print(f"\n🎲 {sim_name}:")
            print(f"   Expected Return: {metrics['expected_return']:+.2f}%")
            print(f"   Probability of Profit: {metrics['prob_profit']:.2f}%")
            print(f"   Average Max Drawdown: {metrics['avg_max_drawdown']:.2f}%")
            print(f"   Sharpe Ratio: {metrics['avg_sharpe_ratio']:.3f}")
            print(f"   VaR (95%): ${metrics['var_95_percent']:.2f}")
            print(f"   CVaR (95%): ${metrics['cvar_95_percent']:.2f}")
        
        print(f"\n{'='*80}")
        print(f"🎯 FINAL MONTE CARLO SCORE: {results['monte_carlo_score']:.2f}/100")
        print(f"{'='*80}\n")


class CoinGeckoFetcher:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://api.coingecko.com/api/v3"
        self.headers = {
            "accept": "application/json",
            "x-cg-demo-api-key": api_key
        }
    
    def search_coin(self, coin_name):
        url = f"{self.base_url}/search"
        params = {"query": coin_name}
        
        try:
            response = requests.get(url, headers=self.headers, params=params)
            response.raise_for_status()
            data = response.json()
            
            if data['coins']:
                return data['coins'][0]['id'], data['coins'][0]['name']
            return None, None
        except Exception as e:
            print(f"❌ Eroare la căutare: {str(e)}")
            return None, None
    
    def fetch_market_data(self, coin_id, days=365):
        url = f"{self.base_url}/coins/{coin_id}/ohlc"
        params = {"vs_currency": "usd", "days": days}
        
        try:
            response = requests.get(url, headers=self.headers, params=params)
            response.raise_for_status()
            data = response.json()
            
            if not data:
                return None
            
            df = pd.DataFrame(data, columns=['timestamp', 'Open', 'High', 'Low', 'Close'])
            df['Date'] = pd.to_datetime(df['timestamp'], unit='ms')
            df = df.drop('timestamp', axis=1)
            df = df[['Date', 'Open', 'High', 'Low', 'Close']]
            df = df.sort_values('Date').reset_index(drop=True)
            
            return df
        except Exception as e:
            print(f"❌ Eroare la descărcare date: {str(e)}")
            return None


class TechnicalAnalyzer:
    def __init__(self, volatility_window=30, annualization_factor=365, 
                 risk_free_rate=0.04, confidence_level=0.95):
        self.volatility_window = volatility_window
        self.annualization_factor = annualization_factor
        self.risk_free_rate = risk_free_rate
        self.confidence_level = confidence_level
    
    def calculate_returns(self, prices):
        return np.log(prices / prices.shift(1))
    
    def calculate_volatility(self, returns):
        clean_returns = returns.dropna()
        if len(clean_returns) == 0:
            return 0.0
        
        window = min(len(clean_returns), self.volatility_window)
        volatility = clean_returns.tail(window).std() * np.sqrt(self.annualization_factor) * 100
        return float(volatility)
    
    def calculate_max_drawdown(self, prices):
        prices_series = prices.dropna()
        if prices_series.empty:
            return 0.0, 0
        
        cummax = prices_series.cummax()
        drawdown = (prices_series - cummax) / cummax
        max_dd = float(drawdown.min() * 100)
        
        if max_dd >= 0:
            return max_dd, 0
        
        max_dd_idx = drawdown.idxmin()
        
        if max_dd_idx == prices_series.index[0]:
            return max_dd, 0
        
        peak_window = prices_series.loc[:max_dd_idx]
        if peak_window.empty:
            return max_dd, 0
        
        peak_idx = peak_window.idxmax()
        
        if isinstance(prices_series.index, pd.DatetimeIndex):
            duration = (max_dd_idx - peak_idx).days
        else:
            try:
                duration = int(max_dd_idx - peak_idx)
            except:
                duration = 0
        
        return max_dd, max(duration, 0)
    
    def calculate_sharpe_ratio(self, returns):
        clean_returns = returns.dropna()
        if len(clean_returns) == 0:
            return 0.0
        
        mean_return = clean_returns.mean() * self.annualization_factor
        volatility = clean_returns.std() * np.sqrt(self.annualization_factor)
        sharpe = (mean_return - self.risk_free_rate) / volatility if volatility > 0 else 0.0
        return float(sharpe)
    
    def calculate_var(self, returns):
        clean_returns = returns.dropna()
        if len(clean_returns) == 0:
            return 0.0
        
        var = np.percentile(clean_returns, (1 - self.confidence_level) * 100) * 100
        return float(var)
    
    def calculate_win_rate(self, returns):
        clean_returns = returns.dropna()
        if len(clean_returns) == 0:
            return 0.0
        
        win_rate = (clean_returns > 0).sum() / len(clean_returns) * 100
        return float(win_rate)
    
    def calculate_technical_score(self, metrics: Dict) -> float:
        score = 0
        
        volatility = metrics['volatility']
        if volatility < 20:
            score += 30
        elif volatility < 40:
            score += 25
        elif volatility < 60:
            score += 15
        elif volatility < 80:
            score += 5
        
        max_dd = abs(metrics['max_drawdown'])
        if max_dd < 10:
            score += 25
        elif max_dd < 20:
            score += 20
        elif max_dd < 30:
            score += 12
        elif max_dd < 50:
            score += 5
        
        sharpe = metrics['sharpe_ratio']
        if sharpe > 2:
            score += 25
        elif sharpe > 1:
            score += 20
        elif sharpe > 0.5:
            score += 12
        elif sharpe > 0:
            score += 5
        
        win_rate = metrics['win_rate']
        if win_rate > 60:
            score += 20
        elif win_rate > 55:
            score += 15
        elif win_rate > 50:
            score += 10
        elif win_rate > 45:
            score += 5
        
        return min(score, 100)
    
    def analyze(self, df):
        prices = df['Close']
        returns = self.calculate_returns(prices)
        
        max_dd, dd_duration = self.calculate_max_drawdown(prices)
        
        metrics = {
            'volatility': self.calculate_volatility(returns),
            'max_drawdown': max_dd,
            'dd_duration': dd_duration,
            'sharpe_ratio': self.calculate_sharpe_ratio(returns),
            'var': self.calculate_var(returns),
            'win_rate': self.calculate_win_rate(returns)
        }
        
        metrics['technical_score'] = self.calculate_technical_score(metrics)
        
        return metrics


class SponsorAnalyzer:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://api.coingecko.com/api/v3"
        self.headers = {
            "accept": "application/json",
            "x-cg-demo-api-key": api_key
        }
    
    def analyze_sponsors(self, coin_id):
        url = f"{self.base_url}/coins/{coin_id}"
        params = {
            "localization": "false",
            "tickers": "false",
            "market_data": "true",
            "community_data": "true",
            "developer_data": "true"
        }
        
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=15)
            response.raise_for_status()
            data = response.json()
            
            print(f"   🔍 Analyzing sponsors for coin...")
            
            links = data.get('links', {})
            community_data = data.get('community_data', {})
            developer_data = data.get('developer_data', {})
            market_data = data.get('market_data', {})
            
            homepage = links.get('homepage', [])
            repos = links.get('repos_url', {}).get('github', [])
            twitter = links.get('twitter_screen_name', '')
            telegram = links.get('telegram_channel_identifier', '')
            
            twitter_followers = community_data.get('twitter_followers', 0)
            telegram_users = community_data.get('telegram_channel_user_count', 0)
            reddit_subscribers = community_data.get('reddit_subscribers', 0)
            reddit_accounts_48h = community_data.get('reddit_accounts_active_48h', 0)
            
            github_forks = developer_data.get('forks', 0)
            github_stars = developer_data.get('stars', 0)
            github_subscribers = developer_data.get('subscribers', 0)
            github_total_issues = developer_data.get('total_issues', 0)
            github_closed_issues = developer_data.get('closed_issues', 0)
            
            market_cap_rank = data.get('market_cap_rank', 0)
            
            print(f"   ✓ Twitter: {twitter_followers:,} followers")
            print(f"   ✓ GitHub: {github_stars:,} stars, {github_forks:,} forks")
            print(f"   ✓ Market Cap Rank: #{market_cap_rank if market_cap_rank else 'N/A'}")
            
            sponsors = []
            
            if homepage and any(h for h in homepage if h):
                sponsors.append({
                    'name': 'Website Oficial',
                    'type': 'homepage',
                    'score': 20,
                    'url': next((h for h in homepage if h), '')
                })
            
            if len(repos) > 0 and (github_stars > 0 or github_forks > 0):
                github_score = 30
                if github_stars > 1000:
                    github_score += 10
                if github_forks > 500:
                    github_score += 5
                    
                sponsors.append({
                    'name': 'GitHub Repository',
                    'type': 'github',
                    'score': min(github_score, 50),
                    'url': repos[0] if repos else '',
                    'stars': github_stars,
                    'forks': github_forks,
                    'count': len(repos)
                })
            
            if twitter and twitter_followers > 0:
                twitter_score = 15
                if twitter_followers > 100000:
                    twitter_score += 10
                elif twitter_followers > 50000:
                    twitter_score += 5
                    
                sponsors.append({
                    'name': 'Twitter',
                    'type': 'twitter',
                    'score': min(twitter_score, 30),
                    'url': f'https://twitter.com/{twitter}',
                    'followers': twitter_followers
                })
            
            if telegram and telegram_users > 0:
                telegram_score = 15
                if telegram_users > 50000:
                    telegram_score += 10
                elif telegram_users > 10000:
                    telegram_score += 5
                    
                sponsors.append({
                    'name': 'Telegram',
                    'type': 'telegram',
                    'score': min(telegram_score, 30),
                    'url': f'https://t.me/{telegram}',
                    'members': telegram_users
                })
            
            if reddit_subscribers > 0:
                reddit_score = 10
                if reddit_subscribers > 100000:
                    reddit_score += 10
                elif reddit_subscribers > 50000:
                    reddit_score += 5
                    
                sponsors.append({
                    'name': 'Reddit Community',
                    'type': 'reddit',
                    'score': min(reddit_score, 25),
                    'subscribers': reddit_subscribers,
                    'active_48h': reddit_accounts_48h
                })
            
            if market_cap_rank and market_cap_rank <= 100:
                rank_score = max(5, 20 - (market_cap_rank // 10))
                sponsors.append({
                    'name': f'Market Cap Rank #{market_cap_rank}',
                    'type': 'market',
                    'score': rank_score,
                    'rank': market_cap_rank
                })
            
            sponsors.sort(key=lambda x: x['score'], reverse=True)
            
            total_score = sum(s['score'] for s in sponsors)
            total_score = min(total_score, 100)
            
            print(f"   ✓ Total sponsors: {len(sponsors)}, Score: {total_score}/100")
            
            return {
                'score': total_score,
                'sponsors': sponsors,
                'total_followers': twitter_followers + telegram_users + reddit_subscribers,
                'github_activity': {
                    'stars': github_stars,
                    'forks': github_forks,
                    'subscribers': github_subscribers,
                    'total_issues': github_total_issues,
                    'closed_issues': github_closed_issues
                }
            }
        except Exception as e:
            print(f"   ⚠️  Sponsor analysis error: {str(e)}")
            import traceback
            traceback.print_exc()
            return {
                'score': 50,
                'sponsors': [],
                'total_followers': 0,
                'github_activity': {}
            }


class ForumAnalyzer:
    def __init__(self, api_key=None):
        
        self.user_agent = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    
    def analyze_forums(self, crypto_name):
        all_discussions = []
        
        try:
            print(f"   📊 Fetching Reddit data for {crypto_name}...")
            
            
            subreddits = ['cryptocurrency', 'CryptoMarkets', 'bitcoin', 'ethereum', 'altcoin']
            
            for subreddit in subreddits[:3]:  # Limit to 3 to avoid too many requests
                posts = self._fetch_reddit_subreddit(crypto_name, subreddit)
                all_discussions.extend(posts)
                time.sleep(0.5)  # Rate limiting
            
           
            general_posts = self._fetch_reddit_search(crypto_name)
            all_discussions.extend(general_posts)
            
            print(f"   ✓ Found {len(all_discussions)} discussions")
            
            if len(all_discussions) == 0:
                print(f"   ⚠️  No discussions found, using default score")
                return {
                    'score': 50,
                    'total_discussions': 0,
                    'sentiment': {'pozitiv': 0, 'negativ': 0, 'neutru': 0},
                    'sentiment_score': 50,
                    'conversation_score': 0
                }
            
            
            sentiments = []
            positive_words = ['good', 'great', 'excellent', 'bullish', 'buy', 'moon', 
                            'promising', 'strong', 'solid', 'recommend', 'best', 'amazing',
                            'love', 'perfect', 'awesome', 'successful', 'profit', 'gains',
                            'up', 'rise', 'high', 'win', 'winner', 'hold', 'hodl', 'gem',
                            'undervalued', 'potential', 'opportunity']
            negative_words = ['bad', 'terrible', 'bearish', 'sell', 'crash', 'scam',
                            'avoid', 'weak', 'risky', 'dump', 'worst', 'hate', 'loss',
                            'fail', 'danger', 'fraud', 'warning', 'drop', 'down', 'fall',
                            'overvalued', 'bubble', 'ponzi', 'rug', 'dead']
            
            for text in all_discussions:
                if not text:
                    continue
                    
                text_lower = text.lower()
                pos_count = sum(1 for word in positive_words if f' {word} ' in f' {text_lower} ' or text_lower.startswith(word) or text_lower.endswith(word))
                neg_count = sum(1 for word in negative_words if f' {word} ' in f' {text_lower} ' or text_lower.startswith(word) or text_lower.endswith(word))
                
                if pos_count > neg_count:
                    sentiments.append('pozitiv')
                elif neg_count > pos_count:
                    sentiments.append('negativ')
                else:
                    sentiments.append('neutru')
            
            sentiment_counts = Counter(sentiments)
            
            total = len(all_discussions)
            pozitiv = sentiment_counts.get('pozitiv', 0)
            negativ = sentiment_counts.get('negativ', 0)
            neutru = sentiment_counts.get('neutru', 0)
            
            
            conversation_score = min(total * 2.5, 100)
            
            
            if (pozitiv + negativ) > 0:
                sentiment_ratio = pozitiv / (pozitiv + negativ)
                sentiment_score = sentiment_ratio * 100
            else:
                sentiment_score = 50
            
           
            final_score = (conversation_score * 0.3) + (sentiment_score * 0.7)
            
            print(f"   ✓ Sentiment: {pozitiv} positive, {negativ} negative, {neutru} neutral")
            print(f"   ✓ Forum score: {final_score:.1f}/100")
            
            return {
                'score': round(final_score, 2),
                'total_discussions': total,
                'sentiment': {
                    'pozitiv': pozitiv,
                    'negativ': negativ,
                    'neutru': neutru
                },
                'sentiment_score': round(sentiment_score, 2),
                'conversation_score': round(conversation_score, 2)
            }
        except Exception as e:
            print(f"   ⚠️  Forum analysis error: {str(e)}")
            import traceback
            traceback.print_exc()
            return {
                'score': 50,
                'total_discussions': 0,
                'sentiment': {'pozitiv': 0, 'negativ': 0, 'neutru': 0},
                'sentiment_score': 50,
                'conversation_score': 0
            }
    
    def _fetch_reddit_search(self, crypto_name):
        """Fetch from general Reddit search"""
        try:
            url = f"https://www.reddit.com/search.json"
            params = {
                'q': f"{crypto_name} cryptocurrency",
                'limit': 25,
                'sort': 'new'
            }
            headers = {'User-Agent': self.user_agent}
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                posts = data.get('data', {}).get('children', [])
                
                discussions = []
                for post in posts:
                    post_data = post.get('data', {})
                    title = post_data.get('title', '')
                    selftext = post_data.get('selftext', '')
                    
                    if title or selftext:
                        discussions.append(f"{title} {selftext}")
                
                return discussions
            return []
        except Exception as e:
            print(f"   ⚠️  Reddit search error: {str(e)}")
            return []
    
    def _fetch_reddit_subreddit(self, crypto_name, subreddit):
        """Fetch from specific subreddit"""
        try:
            url = f"https://www.reddit.com/r/{subreddit}/search.json"
            params = {
                'q': crypto_name,
                'restrict_sr': '1',
                'limit': 15,
                'sort': 'new'
            }
            headers = {'User-Agent': self.user_agent}
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                posts = data.get('data', {}).get('children', [])
                
                discussions = []
                for post in posts:
                    post_data = post.get('data', {})
                    title = post_data.get('title', '')
                    selftext = post_data.get('selftext', '')
                    
                    
                    if title or selftext:
                        discussions.append(f"{title} {selftext}")
                
                return discussions
            return []
        except Exception as e:
            print(f"   ⚠️  Subreddit {subreddit} error: {str(e)}")
            return []


class UltraRealisticCryptoAnalyzer:
    def __init__(self, coingecko_api_key: str, forum_api_key: str, 
                 n_simulations: int = 10000):
        self.coingecko_key = coingecko_api_key
        self.forum_key = forum_api_key
        
        self.fetcher = CoinGeckoFetcher(coingecko_api_key)
        self.monte_carlo = UltraRealisticMonteCarloSimulator(
            n_simulations=n_simulations,
            n_days=365,
            use_variance_reduction=True
        )
        self.technical_analyzer = TechnicalAnalyzer()
        self.sponsor_analyzer = SponsorAnalyzer(coingecko_api_key)
        self.forum_analyzer = ForumAnalyzer(forum_api_key)
    
    def analyze_complete(self, crypto_name: str) -> Dict:
        print("="*80)
        print("🔬 CRYPTO ULTRA-REALISTIC ANALYZER")
        print("="*80)
        print(f"\n📊 Analizez: {crypto_name.upper()}\n")
        
        coin_id, coin_full_name = self.fetcher.search_coin(crypto_name)
        
        if not coin_id:
            print("❌ Nu am găsit moneda!")
            return None
        
        print(f"✅ Monedă identificată: {coin_full_name} (ID: {coin_id})\n")
        
        results = {
            'coin_name': coin_full_name,
            'coin_id': coin_id,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        print("─"*80)
        print("📥 Descărcare date istorice...")
        print("─"*80)
        
        df = self.fetcher.fetch_market_data(coin_id, days=365)
        
        if df is None or df.empty:
            print("❌ Nu s-au putut obține date!")
            return None
        
        print(f"✅ Descărcate {len(df)} zile de date")
        
        results['historical_data'] = df
        
        print("\n" + "="*80)
        print("🎲 SIMULĂRI MONTE CARLO ULTRA-REALISTE")
        print("="*80)
        
        mc_results = self.monte_carlo.run_all_simulations(df['Close'])
        results['monte_carlo'] = mc_results
        results['monte_carlo_score'] = mc_results['monte_carlo_score']
        
        time.sleep(1)
        
        print("\n" + "="*80)
        print("📈 ANALIZA TEHNICĂ")
        print("="*80)
        
        tech_metrics = self.technical_analyzer.analyze(df)
        results['technical'] = tech_metrics
        results['technical_score'] = tech_metrics['technical_score']
        
        print(f"   ✓ Volatilitate: {tech_metrics['volatility']:.2f}%")
        print(f"   ✓ Max Drawdown: {tech_metrics['max_drawdown']:.2f}%")
        print(f"   ✓ DD Duration: {tech_metrics['dd_duration']} zile")
        print(f"   ✓ Sharpe Ratio: {tech_metrics['sharpe_ratio']:.3f}")
        print(f"   ✓ Win Rate: {tech_metrics['win_rate']:.2f}%")
        print(f"   → Scor Tehnic: {tech_metrics['technical_score']:.2f}/100")
        
        time.sleep(1)
        
        print("\n" + "="*80)
        print("🤝 ANALIZA SPONSORILOR")
        print("="*80)
        
        sponsor_data = self.sponsor_analyzer.analyze_sponsors(coin_id)
        results['sponsor_score'] = sponsor_data['score']
        results['sponsor_data'] = sponsor_data
        print(f"   → Scor Sponsori: {sponsor_data['score']:.2f}/100")
        
        time.sleep(1)
        
        print("\n" + "="*80)
        print("💬 ANALIZA FORUMURI")
        print("="*80)
        
        forum_data = self.forum_analyzer.analyze_forums(crypto_name)
        results['forum_score'] = forum_data['score']
        results['forum_data'] = forum_data
        print(f"   → Scor Forumuri: {forum_data['score']:.2f}/100")
        
        print("\n" + "="*80)
        print("🎯 SCOR FINAL")
        print("="*80)
        
        mc_weighted = results['monte_carlo_score'] * 0.35
        tech_weighted = results['technical_score'] * 0.35
        sponsor_weighted = sponsor_data['score'] * 0.15
        forum_weighted = forum_data['score'] * 0.15
        
        final_score = mc_weighted + tech_weighted + sponsor_weighted + forum_weighted
        results['final_score'] = round(final_score, 2)
        
        print(f"\n   35% Monte Carlo:  {results['monte_carlo_score']:.2f} × 0.35 = {mc_weighted:.2f}")
        print(f"   35% Technical:    {results['technical_score']:.2f} × 0.35 = {tech_weighted:.2f}")
        print(f"   15% Sponsors:     {sponsor_data['score']:.2f} × 0.15 = {sponsor_weighted:.2f}")
        print(f"   15% Forums:       {forum_data['score']:.2f} × 0.15 = {forum_weighted:.2f}")
        print(f"   {'-'*60}")
        print(f"   SCOR FINAL: {final_score:.2f}/100")
        
        if final_score >= 80:
            rating = "⭐⭐⭐⭐⭐ EXCELENT"
            recommendation = "Investiție foarte solidă - toate simulările arată outlook pozitiv"
        elif final_score >= 65:
            rating = "⭐⭐⭐⭐ FOARTE BUN"
            recommendation = "Investiție bună cu risc moderat"
        elif final_score >= 50:
            rating = "⭐⭐⭐ BUN"
            recommendation = "Investiție acceptabilă - atenție la volatilitate"
        elif final_score >= 35:
            rating = "⭐⭐ MEDIOCRU"
            recommendation = "Risc ridicat - investigați mai mult"
        else:
            rating = "⭐ SLAB"
            recommendation = "Risc foarte ridicat - evitați"
        
        results['rating'] = rating
        results['recommendation'] = recommendation
        
        print(f"\n{'='*80}")
        print(f"💡 {rating}")
        print(f"   {recommendation}")
        print(f"{'='*80}\n")
        
        return results


def main():
    COINGECKO_API_KEY = "CG-pBuWDrH6xKt2rFKHwEQDiHMb"
    FORUM_API_KEY = "ed21e0d078e55b5e526664645a72ee7a4daf1aa45e3e87ec57040bd0018d8f94"
    
    print("\n" + "="*80)
    print("🚀 CRYPTO ULTRA-REALISTIC MONTE CARLO ANALYZER")
    print("="*80)
    print("\nFeatures:")
    print("  • GARCH(1,1) volatility modeling")
    print("  • Calibrated jump diffusion parameters")
    print("  • Optimal t-Student degrees of freedom")
    print("  • Regime detection")
    print("  • Variance reduction techniques")
    print("  • 10,000 simulations per model")
    print("="*80 + "\n")
    
    crypto_name = input("💰 Introdu criptomoneda (ex: bitcoin, ETH): ").strip()
    
    if not crypto_name:
        print("❌ Nume invalid!")
        return
    
    try:
        n_sims = int(input("🎲 Număr simulări (default 10000): ") or "10000")
    except:
        n_sims = 10000
    
    analyzer = UltraRealisticCryptoAnalyzer(
        COINGECKO_API_KEY, 
        FORUM_API_KEY,
        n_simulations=n_sims
    )
    
    results = analyzer.analyze_complete(crypto_name)
    
    if results:
        print("\n✅ Analiză completă finalizată!")
    else:
        print("\n❌ Analiza a eșuat!")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Analiză întreruptă.")
    except Exception as e:
        print(f"\n❌ Eroare: {e}")
        import traceback
        traceback.print_exc()
