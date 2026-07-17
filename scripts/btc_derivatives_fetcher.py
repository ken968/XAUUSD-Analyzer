"""
BTC Derivatives Fetcher
Fetches funding rate, long/short ratio, and CME basis.
"""

import requests
import pandas as pd
import yfinance as yf
import datetime
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class BTCDerivativesFetcher:
    def __init__(self):
        self.filename = "data/btc_derivatives.csv"
        
    def fetch_cme_basis(self):
        print("Fetching CME Basis (BTC=F vs BTC-USD)...")
        # Let's get the last 30 days
        data = yf.download(["BTC=F", "BTC-USD"], period="30d", interval="1d", progress=False)
        
        if data.empty:
            return pd.DataFrame()
            
        try:
            # Flatten columns if multiindex
            if isinstance(data.columns, pd.MultiIndex):
                cme_close = data['Close']['BTC=F']
                spot_close = data['Close']['BTC-USD']
            else:
                cme_close = data['Close']  # Need to check structure
                return pd.DataFrame()
                
            df = pd.DataFrame({'CME_Price': cme_close, 'Spot_Price': spot_close})
            df['CME_Basis_Pct'] = ((df['CME_Price'] - df['Spot_Price']) / df['Spot_Price']) * 100
            
            df = df.reset_index()
            df = df.rename(columns={'Date': 'Date'})
            df['Date'] = df['Date'].dt.strftime('%Y-%m-%d')
            return df[['Date', 'CME_Basis_Pct']]
        except Exception as e:
            print(f"Failed to fetch CME Basis: {e}")
            return pd.DataFrame()

    def fetch_binance_derivatives(self):
        print("Fetching Binance Long/Short Ratio and Funding Rate...")
        records = []
        try:
            # Long/Short ratio (Top Trader Long/Short Ratio or Global)
            # Binance fapi endpoints
            r = requests.get("https://fapi.binance.com/futures/data/globalLongShortAccountRatio?symbol=BTCUSDT&period=1d&limit=30")
            if r.status_code == 200:
                ls_data = r.json()
                for item in ls_data:
                    dt = datetime.datetime.utcfromtimestamp(item['timestamp'] / 1000).strftime('%Y-%m-%d')
                    records.append({
                        'Date': dt,
                        'LongShort_Ratio': float(item['longShortRatio'])
                    })
                    
            ls_df = pd.DataFrame(records)
            
            # Funding rate
            r2 = requests.get("https://fapi.binance.com/fapi/v1/fundingRate?symbol=BTCUSDT&limit=90") # 3x per day = 30 days
            funding_records = []
            if r2.status_code == 200:
                fund_data = r2.json()
                for item in fund_data:
                    dt = datetime.datetime.utcfromtimestamp(item['fundingTime'] / 1000).strftime('%Y-%m-%d')
                    funding_records.append({
                        'Date': dt,
                        'Funding_Rate': float(item['fundingRate']) * 100 # percentage
                    })
            
            fund_df = pd.DataFrame(funding_records)
            if not fund_df.empty:
                # Average daily funding rate
                fund_df = fund_df.groupby('Date').mean().reset_index()
                
            if not ls_df.empty and not fund_df.empty:
                df = pd.merge(ls_df, fund_df, on='Date', how='outer')
                return df
            elif not ls_df.empty:
                return ls_df
            elif not fund_df.empty:
                return fund_df
                
            return pd.DataFrame()
            
        except Exception as e:
            print(f"Failed to fetch Binance derivatives: {e}")
            return pd.DataFrame()

    def process(self):
        cme_df = self.fetch_cme_basis()
        binance_df = self.fetch_binance_derivatives()
        
        df = pd.DataFrame(columns=['Date'])
        if not cme_df.empty:
            df = pd.merge(df, cme_df, on='Date', how='outer')
        if not binance_df.empty:
            df = pd.merge(df, binance_df, on='Date', how='outer') if not df.empty else binance_df
            
        if not df.empty:
            df['Date'] = pd.to_datetime(df['Date']).dt.strftime('%Y-%m-%d')
            
            # Calculate Z-Scores and trends if we have history
            if os.path.exists(self.filename):
                old_df = pd.read_csv(self.filename)
                combined = pd.concat([old_df, df]).drop_duplicates(subset=['Date'], keep='last').sort_values('Date')
            else:
                combined = df
            
            if 'Funding_Rate' in combined.columns:
                combined['Funding_Rate'] = combined['Funding_Rate'].fillna(0)
                # Z-Score using expanding since we might not have 90 days yet
                mean = combined['Funding_Rate'].rolling(90, min_periods=1).mean()
                std = combined['Funding_Rate'].rolling(90, min_periods=1).std().replace(0, 1)
                combined['Funding_ZScore'] = (combined['Funding_Rate'] - mean) / std
                combined['Funding_Trend_7d'] = combined['Funding_Rate'].diff(7).fillna(0)
                
            combined.to_csv(self.filename, index=False)
            print(f"Saved {len(df)} new derivative records to {self.filename}")
            return True
        return False

if __name__ == "__main__":
    fetcher = BTCDerivativesFetcher()
    fetcher.process()
