import numpy as np
from scipy.stats import norm
import pandas as pd

# --- Black-Scholes 模型 ---
def bs_delta(S, K, T, r, sigma, option_type):
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    return norm.cdf(d1) - 1.0 if option_type == 'put' else norm.cdf(d1)

def bs_price(S, K, T, r, sigma, option_type):
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    if option_type == 'put':
        return K * np.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)
    else:
        return S * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)

def find_strike_by_delta(S, T, r, sigma, target_delta, option_type):
    best_K = S
    min_diff = 1.0
    search_range = np.linspace(S*0.3, S*1.2, 200) if option_type == 'put' else np.linspace(S*0.8, S*3.0, 200)
    for K in search_range:
        delta = bs_delta(S, K, T, r, sigma, option_type)
        if abs(delta - target_delta) < min_diff:
            min_diff = abs(delta - target_delta)
            best_K = K
    return round(best_K, 2)

# --- 小兵類別定義 ---
class Troop:
    def __init__(self, troop_id, ticker, initial_state, initial_funds, dte=21, target_delta=0.3):
        self.troop_id = troop_id          # 部隊番號
        self.ticker = ticker              # 負責標的
        self.state = initial_state        # 狀態："CASH" 或 "STOCK"
        self.cash = initial_funds if initial_state == "CASH" else 0
        self.shares = initial_funds if initial_state == "STOCK" else 0  # 若初始為股票，傳入的是股數 (預設100)
        self.dte = dte                    # 任務週期 (天)
        self.target_delta = target_delta  # 目標 Delta 防線
        
        # 任務執行中狀態
        self.active_strike = 0
        self.days_to_expiry = 0
        self.premium_earned_total = 0

    def execute_mission(self, current_price, current_iv, r, slippage):
        """派遣任務：賣出選擇權收租"""
        T = self.dte / 252.0
        self.days_to_expiry = self.dte
        premium_received = 0
        action = ""

        if self.state == "CASH":
            # 任務：Sell Put
            self.active_strike = find_strike_by_delta(current_price, T, r, current_iv, -self.target_delta, 'put')
            premium_per_share = bs_price(current_price, self.active_strike, T, r, current_iv, 'put') * slippage
            # 只用持有的現金做擔保，不使用槓桿
            num_options = self.cash / self.active_strike 
            premium_received = premium_per_share * num_options
            action = "Sell Put"
            
        elif self.state == "STOCK":
            # 任務：Sell Call
            self.active_strike = find_strike_by_delta(current_price, T, r, current_iv, self.target_delta, 'call')
            premium_per_share = bs_price(current_price, self.active_strike, T, r, current_iv, 'call') * slippage
            premium_received = premium_per_share * self.shares
            action = "Sell Call"

        self.premium_earned_total += premium_received
        return premium_received, action, self.active_strike

    def settle_mission(self, settlement_price):
        """任務結算：判斷是否接刀或賣飛"""
        result = "Continue"
        if self.state == "CASH":
            if settlement_price <= self.active_strike:
                # 接刀：現金轉股票
                self.shares = self.cash / self.active_strike
                self.cash = 0
                self.state = "STOCK"
                result = "Assigned (Bought Stock)"
        elif self.state == "STOCK":
            if settlement_price >= self.active_strike:
                # 賣飛：股票轉現金
                self.cash = self.shares * self.active_strike
                self.shares = 0
                self.state = "CASH"
                result = "Called Away (Sold Stock)"
        
        self.active_strike = 0
        return result

    def get_nav(self, current_price):
        """計算部隊當前總價值"""
        return self.cash + (self.shares * current_price)
