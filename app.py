import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import io
from troop import Troop

st.set_page_config(page_title="部隊化滾輪法指揮中心", layout="wide")
st.title("🛡️ 部隊化滾輪法 (Unit-Based Wheel) 指揮中心")

# --- UI 側邊欄設定 ---
with st.sidebar:
    st.header("⚙️ 戰略參數設定")
    TICKER = st.text_input("目標標的", "NVDA")
    INITIAL_CAPITAL = st.number_input("總本金 (USD/TWD)", value=10000000, step=100000)
    UNIT_SHARES = st.number_input("部隊編制 (每單位股數)", value=100, step=10)
    TARGET_DELTA = st.slider("目標 Delta 防線", 0.1, 0.5, 0.3, 0.05)
    DTE = st.slider("任務週期 (天)", 7, 45, 21, 7)
    START_DATE = st.date_input("回測起始日", pd.to_datetime("2021-01-01"))
    END_DATE = st.date_input("回測結束日", pd.to_datetime("2026-05-01"))
    run_button = st.button("🚀 發動戰役", type="primary")

if run_button:
    with st.spinner(f"📡 正在從前線獲取 {TICKER} 歷史數據並進行兵棋推演..."):
        # 1. 抓取數據
        df = yf.download(TICKER, start=START_DATE, end=END_DATE, progress=False)
        if df.empty:
            st.error("找不到該標的數據，請確認代號。")
            st.stop()
            
        close_prices = df['Close'][TICKER] if isinstance(df.columns, pd.MultiIndex) else df['Close']
        df_sim = pd.DataFrame({'Close': close_prices})
        df_sim['Return'] = df_sim['Close'].pct_change()
        df_sim['HV'] = df_sim['Return'].rolling(window=21).std() * np.sqrt(252)
        df_sim = df_sim.bfill()

        dates = df_sim.index
        prices = df_sim['Close'].values
        hvs = df_sim['HV'].values

        # 2. 啟動總司令部金庫
        central_cash_pool = INITIAL_CAPITAL
        active_troops = []
        trade_log = []
        bh_shares = INITIAL_CAPITAL / prices[0]
        RISK_FREE_RATE = 0.04
        SLIPPAGE = 0.90

        # 3. 每日推進回測
        for i in range(len(prices)):
            today = dates[i].strftime('%Y-%m-%d')
            current_price = prices[i]
            current_iv = max(hvs[i], 0.25)
            
            # 結算到期部隊
            for troop in active_troops:
                if troop.days_to_expiry > 0:
                    troop.days_to_expiry -= 1
                    if troop.days_to_expiry == 0:
                        settlement_result = troop.settle_mission(current_price)
                        if settlement_result != "Continue":
                            trade_log.append({
                                "Date": today, "Troop ID": troop.troop_id, "Action": f"⚠️ {settlement_result}",
                                "Underlying Price": round(current_price, 2), "Strike": "-", "Premium Received": 0
                            })
            
            # 編制新部隊
            unit_cost = current_price * UNIT_SHARES
            while central_cash_pool >= unit_cost:
                new_troop_id = f"Unit_{len(active_troops) + 1}"
                new_troop = Troop(troop_id=new_troop_id, ticker=TICKER, initial_state="CASH", initial_funds=unit_cost, dte=DTE, target_delta=TARGET_DELTA)
                active_troops.append(new_troop)
                central_cash_pool -= unit_cost
                trade_log.append({
                    "Date": today, "Troop ID": new_troop_id, "Action": "🎖️ 成立新部隊",
                    "Underlying Price": round(current_price, 2), "Strike": "-", "Premium Received": 0
                })

            # 閒置部隊派遣任務
            for troop in active_troops:
                if troop.days_to_expiry == 0:
                    premium, action, strike = troop.execute_mission(current_price, current_iv, RISK_FREE_RATE, SLIPPAGE)
                    central_cash_pool += premium
                    trade_log.append({
                        "Date": today, "Troop ID": troop.troop_id, "Action": action,
                        "Underlying Price": round(current_price, 2), "Strike": strike, "Premium Received": round(premium, 2)
                    })

        # 4. 戰役結算與 UI 呈現
        total_troops_nav = sum(troop.get_nav(prices[-1]) for troop in active_troops)
        final_wheel_nav = central_cash_pool + total_troops_nav
        final_bh_nav = bh_shares * prices[-1]
        total_premium_ever = sum(troop.premium_earned_total for troop in active_troops)

        st.success("✅ 兵棋推演完成！")
        
        # 顯示 KPI 卡片
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("B&H 終局資產", f"${final_bh_nav:,.0f}")
        col2.metric("部隊化滾輪 終局資產", f"${final_wheel_nav:,.0f}")
        col3.metric("總收繳租金 (純現金流)", f"${total_premium_ever:,.0f}")
        col4.metric("派遣部隊總數", f"{len(active_troops)} 支")

        # 提供 CSV 下載
        df_log = pd.DataFrame(trade_log)
        st.subheader("📝 部隊作戰日誌")
        
        csv = df_log.to_csv(index=False).encode('utf-8-sig')
        st.download_button(
            label="📥 下載完整作戰日誌 (CSV)",
            data=csv,
            file_name=f"{TICKER}_Troop_Log.csv",
            mime='text/csv',
        )
        st.dataframe(df_log, height=400)
