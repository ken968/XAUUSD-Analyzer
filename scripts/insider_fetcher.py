"""
Insider Fetcher
Fetches SEC Form 4 insider trading data (Buys vs Sells) as a sentiment proxy.
Uses OpenInsider for aggregated market sentiment.
"""

import pandas as pd
import requests
from bs4 import BeautifulSoup
import datetime
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class InsiderFetcher:
    def __init__(self):
        self.filename = "data/market_insider_sentiment.csv"
        # Using openinsider top officer purchases
        self.url_buys = "http://openinsider.com/insider-purchases-25k"
        self.url_sales = "http://openinsider.com/insider-sales-100k"
        
    def fetch_recent_activity(self):
        print("Fetching Insider Activity from OpenInsider...")
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        try:
            # We fetch simply the number of significant transactions as a proxy
            # This would be run daily to build history
            
            # Buys
            r_buys = requests.get(self.url_buys, headers=headers, timeout=10)
            df_buys = pd.read_html(r_buys.text)[11] if len(pd.read_html(r_buys.text)) > 11 else pd.DataFrame()
            
            # Sales
            r_sales = requests.get(self.url_sales, headers=headers, timeout=10)
            df_sales = pd.read_html(r_sales.text)[11] if len(pd.read_html(r_sales.text)) > 11 else pd.DataFrame()
            
            buy_count = len(df_buys)
            sell_count = len(df_sales)
            
            buy_vol = 0
            if not df_buys.empty and 'Value' in df_buys.columns:
                df_buys['Value'] = df_buys['Value'].astype(str).str.replace('$', '').str.replace(',', '', regex=True)
                buy_vol = pd.to_numeric(df_buys['Value'], errors='coerce').sum()
                
            sell_vol = 0
            if not df_sales.empty and 'Value' in df_sales.columns:
                df_sales['Value'] = df_sales['Value'].astype(str).str.replace('$', '').str.replace(',', '', regex=True)
                sell_vol = pd.to_numeric(df_sales['Value'], errors='coerce').sum()
            
            buy_sell_ratio = buy_vol / (sell_vol + 1e-5)
            
            today_str = datetime.datetime.now().strftime('%Y-%m-%d')
            
            record = pd.DataFrame([{
                'Date': today_str,
                'Insider_Buy_Count': buy_count,
                'Insider_Sell_Count': sell_count,
                'Insider_Buy_Vol': buy_vol,
                'Insider_Sell_Vol': sell_vol,
                'Insider_Buy_Sell_Ratio': buy_sell_ratio
            }])
            
            return record
        except Exception as e:
            print(f"Failed to fetch insider data: {e}")
            return pd.DataFrame()
            
    def process(self):
        df = self.fetch_recent_activity()
        if not df.empty:
            if os.path.exists(self.filename):
                old_df = pd.read_csv(self.filename)
                combined = pd.concat([old_df, df]).drop_duplicates(subset=['Date'], keep='last').sort_values('Date')
            else:
                combined = df
            combined.to_csv(self.filename, index=False)
            print(f"Saved insider sentiment to {self.filename}")
            return True
        return False

if __name__ == "__main__":
    fetcher = InsiderFetcher()
    fetcher.process()
