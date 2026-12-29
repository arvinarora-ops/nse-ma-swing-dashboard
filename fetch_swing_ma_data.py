#!/usr/bin/env python3
"""
NSE Moving Averages Swing Trading Engine (Multi-Segment: MidSmallcap 400, NSE 500, NSE Cash).

Zero external dependencies (Python 3 standard library only).
Implements Vladislav's Freedom Trades Edition 92 Moving Averages framework ("Article Method")
alongside clearly separated "Proposed NSE Enhancements":
  - Both SMA (Article Default) and EMA (Faster Alternative System) for 9, 10, 20, 50, 200 DMA
  - Exact slopes (rising / flat / declining) for 10, 20, 50, 200 DMA
  - 50 DMA health (losses in last 20 sessions) & sideways/choppy MA cross detection
  - Three Core Scanners + Tightness:
      1. Breakout (confirmed uptrend, close > 20D resistance, vol >= 1.5x 10D avg)
      2. First Pullback to Rising 20 DMA (orderly contraction + drying volume near 20 DMA)
      3. Undercut & Reclaim (brief undercut of 20/50 DMA or swing low + decisive reclaim close)
      4. Tightness near Rising 10/20 DMA (range compression + dry volume)
  - 10 DMA Daily-Close Trailing Status (Hold / Intraday Dip Recovered / Close Below 10 DMA Exit)
    + 9 DMA short trailing reference
  - Extension above 50 DMA in ATR(14) multiples (Article 7 ATR trim zone rule)
  - Proposed NSE Enhancements: RSI(14) [55-70], MACD(12,26,9) histogram rising,
    Supertrend(10,3) daily state, 10-day Vol Ratio, Relative Strength vs Nifty 500 & Sector,
    Liquidity (10D Avg Traded Value in ₹ Cr)
  - Chart-anchored Trade Plan: Entry Trigger, Stop-Loss, Risk/Share, 1R / 2R / 3R, 7-ATR Trim Price
  - Market Regime (Nifty 50, Nifty 500, Midcap 50, Smallcap 250 + segment breadth) & Sector RS
  - Splits compact 160-bar daily OHLCV into per-segment JSON files for fast interactive charts
"""

import concurrent.futures
import datetime
import json
import math
import os
import socket
import statistics
import sys
import time
import urllib.parse
import urllib.request

socket.setdefaulttimeout(10)

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Official Nifty 500 constituent symbols (verified from NSE Archives ind_nifty500list.csv)
NIFTY_500_SYMBOLS = [
    "360ONE", "AADHARHFC", "AARTIIND", "AAVAS", "ABB", "ABBOTINDIA", "ABCAPITAL", "ABDL",
    "ABREL", "ABSLAMC", "ACC", "ACE", "ACMESOLAR", "ADANIENSOL", "ADANIENT", "ADANIGREEN",
    "ADANIPORTS", "ADANIPOWER", "AEGISLOG", "AETHER", "AFCONS", "AFFLE", "AIAENG", "AJANTPHARM",
    "ALKEM", "AMBER", "AMBUJACEM", "ANANDRATHI", "ANANTRAJ", "ANGELONE", "APARINDS", "APLAPOLLO",
    "APOLLOHOSP", "APOLLOTYRE", "APTUS", "ARE&M", "ASAHIINDIA", "ASHOKLEY", "ASIANPAINT", "ASTERDM",
    "ASTRAL", "ATGL", "ATUL", "AUBANK", "AUROPHARMA", "AVANTIFEED", "AWL", "AXISBANK",
    "AZAD", "BAJAJ-AUTO", "BAJAJFINSV", "BAJAJHFL", "BAJAJHLDNG", "BAJFINANCE", "BALKRISIND", "BALRAMCHIN",
    "BANDHANBNK", "BANKBARODA", "BANKINDIA", "BATAINDIA", "BBOX", "BDL", "BEL", "BEML",
    "BERGEPAINT", "BHARATFORG", "BHARTIARTL", "BHARTIHEXA", "BHEL", "BIOCON", "BLS", "BLUESTARCO",
    "BOSCHLTD", "BPCL", "BRIGADE", "BRITANNIA", "BSE", "BSOFT", "CAMS", "CANBK",
    "CANFINHOME", "CAPLIPOINT", "CARBORUNIV", "CARTRADE", "CASTROLIND", "CCL", "CDSL", "CEATLTD",
    "CENTRALBK", "CESC", "CGCL", "CGPOWER", "CHAMBLFERT", "CHENNPETRO", "CHOLAFIN", "CHOLAHLDNG",
    "CIEINDIA", "CIPLA", "CLEAN", "COALINDIA", "COCHINSHIP", "COFORGE", "COLPAL", "CONCOR",
    "CONCORDBIO", "COROMANDEL", "CRAFTSMAN", "CREDITACC", "CRISIL", "CROMPTON", "CUB", "CUMMINSIND",
    "CYIENT", "DABUR", "DALBHARAT", "DATAPATTNS", "DEEPAKFERT", "DEEPAKNTR", "DELHIVERY", "DEVYANI",
    "DIVISLAB", "DIXON", "DLF", "DMART", "DOMS", "DRREDDY", "ECLERX", "EICHERMOT",
    "EIDPARRY", "EIHOTEL", "ELECON", "ELGIEQUIP", "EMAMILTD", "EMCURE", "ENDURANCE", "ENGINERSIN",
    "ESCORTS", "ETERNAL", "EXIDEIND", "FACT", "FEDERALBNK", "FINCABLES", "FIRSTCRY", "FIVESTAR",
    "FLUOROCHEM", "FORCEMOT", "FORTIS", "FSL", "GABRIEL", "GAIL", "GESHIP", "GICRE",
    "GILLETTE", "GLAND", "GLAXO", "GLENMARK", "GMDCLTD", "GMRAIRPORT", "GODFRYPHLP", "GODREJCP",
    "GODREJIND", "GODREJPROP", "GPIL", "GRANULES", "GRAPHITE", "GRASIM", "GRAVITA", "GRSE",
    "GVT&D", "HAL", "HAVELLS", "HBLENGINE", "HCLTECH", "HDFCAMC", "HDFCBANK", "HDFCLIFE",
    "HEROMOTOCO", "HFCL", "HINDALCO", "HINDCOPPER", "HINDPETRO", "HINDUNILVR", "HINDZINC", "HOMEFIRST",
    "HONASA", "HONAUT", "HSCL", "HUDCO", "HYUNDAI", "ICICIBANK", "ICICIGI", "ICICIPRULI",
    "IDBI", "IDEA", "IDFCFIRSTB", "IEX", "IFCI", "IGL", "IIFL", "INDHOTEL",
    "INDIACEM", "INDIAMART", "INDIANB", "INDIGO", "INDUSINDBK", "INDUSTOWER", "INFY", "INOXINDIA",
    "INOXWIND", "INTELLECT", "IOB", "IOC", "IPCALAB", "IRB", "IRCON", "IRCTC",
    "IREDA", "IRFC", "ITC", "ITCHOTELS", "ITI", "J&KBANK", "JBMA", "JINDALSAW",
    "JINDALSTEL", "JIOFIN", "JKCEMENT", "JKTYRE", "JMFINANCIL", "JPPOWER", "JSL", "JSWENERGY",
    "JSWINFRA", "JSWSTEEL", "JUBLFOOD", "JUBLINGREA", "JWL", "JYOTICNC", "KAJARIACER", "KALYANKJIL",
    "KARURVYSYA", "KAYNES", "KEC", "KEI", "KFINTECH", "KIMS", "KIRLOSBROS", "KIRLOSENG",
    "KOTAKBANK", "KPIL", "KPITTECH", "KPRMILL", "KSB", "LALPATHLAB", "LAURUSLABS", "LEMONTREE",
    "LICHSGFIN", "LICI", "LINDEINDIA", "LLOYDSME", "LODHA", "LT", "LTF", "LTFOODS",
    "LTIM", "LTTS", "LUPIN", "M&M", "M&MFIN", "MAHABANK", "MANAPPURAM", "MANKIND",
    "MARICO", "MARUTI", "MAXHEALTH", "MAZDOCK", "MCX", "MEDANTA", "MFSL", "MGL",
    "MINDACORP", "MMTC", "MOTHERSON", "MOTILALOFS", "MPHASIS", "MRF", "MRPL", "MSUMI",
    "MTARTECH", "MUTHOOTFIN", "NAM-INDIA", "NATCOPHARM", "NATIONALUM", "NAUKRI", "NAVA", "NAVINFLUOR",
    "NBCC", "NCC", "NESTLEIND", "NETWEB", "NEULANDLAB", "NH", "NHPC", "NIACL",
    "NLCINDIA", "NMDC", "NSLNISP", "NTPC", "NTPCGREEN", "NUVAMA", "NUVOCO", "NYKAA",
    "OBEROIRLTY", "OFSS", "OIL", "OLAELEC", "OLECTRA", "ONGC", "PAGEIND", "PARADEEP",
    "PATANJALI", "PAYTM", "PCBL", "PERSISTENT", "PETRONET", "PFC", "PGEL", "PHOENIXLTD",
    "PIDILITIND", "PIIND", "PNB", "PNBHOUSING", "POLICYBZR", "POLYCAB", "POLYMED", "POONAWALLA",
    "POWERGRID", "POWERINDIA", "PPLPHARMA", "PREMIERENE", "PRESTIGE", "PVRINOX", "RADICO", "RAILTEL",
    "RAINBOW", "RAMCOCEM", "RBLBANK", "RECLTD", "REDINGTON", "RELIANCE", "RHIM", "RITES",
    "RKFORGE", "RPOWER", "RRKABEL", "RVNL", "SAGILITY", "SAIL", "SAMMAANCAP", "SANSERA",
    "SARDAEN", "SBICARD", "SBILIFE", "SBIN", "SCHAEFFLER", "SCHNEIDER", "SCI", "SHREECEM",
    "SHRIRAMFIN", "SHYAMMETL", "SIEMENS", "SIGNATURE", "SJVN", "SOBHA", "SOLARINDS", "SONACOMS",
    "SRF", "STARHEALTH", "STLTECH", "SUMICHEM", "SUNDARMFIN", "SUNPHARMA", "SUNTV", "SUPREMEIND",
    "SUZLON", "SWIGGY", "SYNGENE", "SYRMA", "TARIL", "TATACHEM", "TATACOMM", "TATACONSUM",
    "TATAELXSI", "TATAINVEST", "TATAPOWER", "TATASTEEL", "TATATECH", "TBOTEK", "TCS", "TDPOWERSYS",
    "TECHM", "TECHNOE", "TEGA", "TEJASNET", "THERMAX", "TIINDIA", "TIMKEN", "TITAGARH",
    "TITAN", "TMPV", "TORNTPHARM", "TORNTPOWER", "TRENT", "TRIDENT", "TRITURBINE", "TTML",
    "TVSMOTOR", "UBL", "UCOBANK", "UJJIVANSFB", "ULTRACEMCO", "UNIONBANK", "UNITDSPR", "UNOMINDA",
    "UPL", "USHAMART", "UTIAMC", "VBL", "VEDL", "VIJAYA", "VOLTAS", "VTL",
    "WAAREEENER", "WELCORP", "WELSPUNLIV", "WHIRLPOOL", "WIPRO", "WOCKPHARMA", "YESBANK", "ZEEL",
    "ZENSARTECH", "ZENTEC", "ZFCVINDIA", "ZYDUSLIFE", "ZYDUSWELL",
]

# Official Nifty 100 Large-Cap constituents (Nifty 50 + Nifty Next 50)
# Nifty MidSmallcap 400 = NIFTY_500_SYMBOLS minus NIFTY_100_SYMBOLS
NIFTY_100_SYMBOLS = {
    # Nifty 50
    "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK", "BAJAJ-AUTO",
    "BAJFINANCE", "BAJAJFINSV", "BEL", "BHARTIARTL", "CIPLA", "COALINDIA",
    "DRREDDY", "EICHERMOT", "ETERNAL", "GRASIM", "HCLTECH", "HDFCBANK",
    "HDFCLIFE", "HEROMOTOCO", "HINDALCO", "HINDUNILVR", "ICICIBANK", "INDUSINDBK",
    "INFY", "ITC", "JIOFIN", "JSWSTEEL", "KOTAKBANK", "LT",
    "M&M", "MARUTI", "NESTLEIND", "NTPC", "ONGC", "POWERGRID",
    "RELIANCE", "SBILIFE", "SHRIRAMFIN", "SBIN", "SUNPHARMA", "TCS",
    "TATACONSUM", "TMPV", "TATASTEEL", "TECHM", "TITAN", "TRENT",
    "ULTRACEMCO", "WIPRO",
    # Nifty Next 50
    "ABB", "ADANIENSOL", "ADANIGREEN", "ADANIPOWER", "AMBUJACEM", "BAJAJHFL",
    "BAJAJHLDNG", "BANKBARODA", "BOSCHLTD", "BPCL", "BRITANNIA", "CANBK",
    "CGPOWER", "CHOLAFIN", "DABUR", "DIVISLAB", "DLF", "DMART",
    "GAIL", "GODREJCP", "HAL", "HAVELLS", "HYUNDAI", "ICICIGI",
    "ICICIPRULI", "INDHOTEL", "INDIGO", "IOC", "IRFC", "JINDALSTEL",
    "JSWENERGY", "LICI", "LODHA", "LTIM", "MAXHEALTH", "MAZDOCK",
    "MOTHERSON", "NAUKRI", "PFC", "PIDILITIND", "PNB", "RECLTD",
    "SHREECEM", "SIEMENS", "SWIGGY", "TATAPOWER", "TORNTPHARM", "TVSMOTOR",
    "UNITDSPR", "VBL", "VEDL", "ZYDUSLIFE",
}

# Active NSE F&O Equities (for F&O risk badge & filtering)
NSE_FNO_SYMBOLS = {
    "360ONE", "ABB", "ABCAPITAL", "ADANIENSOL", "ADANIENT", "ADANIGREEN", "ADANIPORTS", "ALKEM",
    "AMBER", "AMBUJACEM", "ANGELONE", "APLAPOLLO", "APOLLOHOSP", "ASHOKLEY", "ASIANPAINT", "ASTRAL",
    "AUBANK", "AUROPHARMA", "AXISBANK", "BAJAJ-AUTO", "BAJAJFINSV", "BAJFINANCE", "BANDHANBNK", "BANKBARODA",
    "BANKINDIA", "BDL", "BEL", "BHARATFORG", "BHARTIARTL", "BHEL", "BIOCON", "BLUESTARCO",
    "BOSCHLTD", "BPCL", "BRITANNIA", "BSE", "CAMS", "CANBK", "CDSL", "CGPOWER",
    "CHOLAFIN", "CIPLA", "COALINDIA", "COFORGE", "COLPAL", "CONCOR", "CROMPTON", "CUMMINSIND",
    "CYIENT", "DABUR", "DALBHARAT", "DELHIVERY", "DIVISLAB", "DIXON", "DLF", "DMART",
    "DRREDDY", "EICHERMOT", "ETERNAL", "EXIDEIND", "FEDERALBNK", "FORTIS", "GAIL", "GLENMARK",
    "GMRAIRPORT", "GODREJCP", "GODREJPROP", "GRANULES", "GRASIM", "HAL", "HAVELLS", "HCLTECH",
    "HDFCAMC", "HDFCBANK", "HDFCLIFE", "HEROMOTOCO", "HFCL", "HINDALCO", "HINDCOPPER", "HINDPETRO",
    "HINDUNILVR", "HINDZINC", "HUDCO", "ICICIBANK", "ICICIGI", "ICICIPRULI", "IDEA", "IDFCFIRSTB",
    "IEX", "IGL", "IIFL", "INDHOTEL", "INDIANB", "INDIGO", "INDUSINDBK", "INDUSTOWER",
    "INFY", "INOXWIND", "IOC", "IRB", "IRCTC", "IREDA", "IRFC", "ITC",
    "JINDALSTEL", "JIOFIN", "JSL", "JSWENERGY", "JSWSTEEL", "JUBLFOOD", "KALYANKJIL", "KAYNES",
    "KEI", "KFINTECH", "KOTAKBANK", "KPITTECH", "LAURUSLABS", "LICHSGFIN", "LICI", "LODHA",
    "LT", "LTF", "LTIM", "LUPIN", "M&M", "M&MFIN", "MANAPPURAM", "MANKIND",
    "MARICO", "MARUTI", "MAXHEALTH", "MAZDOCK", "MCX", "MFSL", "MGL", "MOTHERSON",
    "MPHASIS", "MUTHOOTFIN", "NATIONALUM", "NAUKRI", "NBCC", "NCC", "NESTLEIND", "NHPC",
    "NMDC", "NTPC", "NUVAMA", "NYKAA", "OBEROIRLTY", "OFSS", "OIL", "ONGC",
    "PAGEIND", "PATANJALI", "PAYTM", "PERSISTENT", "PETRONET", "PFC", "PGEL", "PHOENIXLTD",
    "PIDILITIND", "PIIND", "PNB", "PNBHOUSING", "POLICYBZR", "POLYCAB", "POONAWALLA", "POWERGRID",
    "PRESTIGE", "RBLBANK", "RECLTD", "RELIANCE", "RVNL", "SAIL", "SBICARD", "SBILIFE",
    "SBIN", "SHREECEM", "SHRIRAMFIN", "SIEMENS", "SJVN", "SOLARINDS", "SONACOMS", "SRF",
    "SUNPHARMA", "SUPREMEIND", "SUZLON", "SYNGENE", "TATACHEM", "TATACOMM", "TATACONSUM", "TATAELXSI",
    "TATAPOWER", "TATASTEEL", "TATATECH", "TCS", "TECHM", "TIINDIA", "TITAGARH", "TITAN",
    "TMPV", "TORNTPHARM", "TORNTPOWER", "TRENT", "TVSMOTOR", "ULTRACEMCO", "UNIONBANK", "UNITDSPR",
    "UNOMINDA", "UPL", "VBL", "VEDL", "VOLTAS", "WIPRO", "YESBANK", "ZYDUSLIFE",
}

# Fallback seed of liquid pure NSE Cash (Ex-Nifty 500) symbols if TradingView Scanner is unreachable
NSE_CASH_FALLBACK = [
    "FAZE3Q", "HUBTOWN", "SPAL", "SYNCOMF", "PARAS", "KPIGREEN", "WAAREERTL", "ORIANA",
    "SWSOLAR", "SHAKTIPUMP", "WEBSOL", "GENSOL", "PGIL", "KITEX", "PGHL", "E2E",
    "ORIENTTECH", "NEWGEN", "TANLA", "RATEGAIN", "ZAGGLE", "IXIGO", "CIGNITITEC", "DATAMATICS",
    "HAPPSTMNDS", "LATENTVIEW", "MASTEK", "NAZARA", "ROUTE", "SAKSOFT", "SUBEXLTD", "AURIONPRO",
    "ELECON", "TDPS", "VOLTAMP", "TRANSRAILL", "SKIPPER", "APARINDS", "TEXRAIL", "JUPITER",
    "GARFIBRES", "ANUP", "ISGEC", "PRAJIND", "IONEXCHANG", "VAIBHAVGBL", "ETHOSLTD", "SENCO",
    "PCJEWELLER", "SULA", "TI", "GLOBUSSPR", "EMUDHRA", "CMSINFO", "SIS", "QUESS",
    "TEAMLEASE", "PRUDENT", "SHAREINDIA", "GEOJITFSL", "IIFLCAPS", "NUVOCO", "JKPAPER", "WESTLIFE",
    "SAFARI", "VIPIND", "GREENPANEL", "CENTURYPLY", "CERA", "SOMANYCERA", "PRINCEPIPE", "FINPIPE",
    "ASTRAMICRO", "DCXINDIA", "IDEAFORGE", "MTARTECH", "UNIPARTS", "ROLEXRINGS", "JAMNAAUTO", "SUBROS",
    "FIEMIND", "LUMAXTECH", "PRICOL", "SHARDACROP", "DHANUKA", "RALLIS", "SUDARSCHEM", "NEOGEN",
    "ROSSARI", "AMI", "FINEORG", "GALAXYSURF", "NOCIL", "BALAMINES", "ALKYLAMINE", "VINATIORGA",
    "AARTIDRUGS", "MARKSANS", "SEQUENT", "STRIDES", "FDC", "JUBLPHARMA", "SUVENPHAR", "ERIS",
    "KOVAI", "YATHARTH", "ARTEMISMED", "HCG", "THYROCARE", "METROPOLIS", "KRSNAA", "GUJGASLTD",
    "ATGL", "GSPL", "DEEPAKNI", "GNFC", "GSFC", "RCF", "NFL", "FACT",
    "MADRASFERT", "SPIC", "COROMANDEL", "CHAMBLFERT", "DCMSHRIRAM", "EIDPARRY", "TRIVENI", "RENUKA",
    "DWARKESH", "DALMIASUG", "AVADHSUGAR", "PRAKASH", "MAITHANALL", "MOIL", "GRAVITA", "HINDOILEXP",
    "SELAN", "JINDALDRIL", "DEEPINDS", "ABAN", "GMDCLTD", "SURYAROSNI", "RATNAMANI", "MAHASTEEL",
    "ELECTCAST", "JTLIND", "HITECH", "GOODLUCK", "MANINDS", "WELENT", "HGINFRA", "KNRCON",
    "PNCINFRA", "GRINFRA", "ASHOKA", "DILIPBUILD", "ITDCEM", "AHLUCONT", "PSPPROJECT", "CAPACITE",
    "PATELENG", "JKIL", "MANINFRA", "TARC", "KOLTEPATIL", "SUNTECK", "PURVA", "MAHLIFE",
    "ARVSMART", "ASHIANA", "MAXESTATES", "DBL", "JSFB", "EQUITASBNK", "SURYODAY", "CSBBANK",
    "DCBBANK", "SOUTHBANK", "KTKBANK", "TMB", "DHANBANK", "REPCOHOME", "APTUS", "HOMEFIRST",
    "FEDFINA", "SBFC", "UGROCAP", "MASFIN", "ARMANFIN", "SPANDANA", "FUSION", "SATIN",
]

BENCHMARK_INDICES = [
    ("Nifty 50", "^NSEI", "Large Cap Benchmark"),
    ("Nifty 500", "^CRSLDX", "Broad Market Benchmark"),
    ("Nifty Midcap 50", "^NSEMDCP50", "Midcap Swing Benchmark"),
    ("Smallcap 250 ETF", "HDFCSML250.NS", "Smallcap 250 Proxy"),
]

SECTOR_INDICES = {
    "Banking": "^NSEBANK",
    "Financial Services": "NIFTY_FIN_SERVICE.NS",
    "IT": "^CNXIT",
    "Pharma & Health": "^CNXPHARMA",
    "Auto": "^CNXAUTO",
    "FMCG": "^CNXFMCG",
    "Metals & Mining": "^CNXMETAL",
    "Energy & Oil": "^CNXENERGY",
    "Infra & CapGoods": "^CNXINFRA",
    "Realty": "^CNXREALTY",
    "PSU Bank": "^CNXPSUBANK",
    "Consumption": "^CNXCONSUM",
}

# Map TradingView sector strings to our 12 NSE Sector Indices
TV_SECTOR_TO_NSE = {
    "Finance": "Financial Services",
    "Commercial Services": "Infra & CapGoods",
    "Technology Services": "IT",
    "Electronic Technology": "IT",
    "Health Technology": "Pharma & Health",
    "Health Services": "Pharma & Health",
    "Consumer Durables": "Consumption",
    "Consumer Non-Durables": "FMCG",
    "Consumer Services": "Consumption",
    "Retail Trade": "Consumption",
    "Producer Manufacturing": "Infra & CapGoods",
    "Industrial Services": "Infra & CapGoods",
    "Process Industries": "Metals & Mining",
    "Non-Energy Minerals": "Metals & Mining",
    "Energy Minerals": "Energy & Oil",
    "Utilities": "Energy & Oil",
    "Transportation": "Infra & CapGoods",
    "Distribution Services": "Infra & CapGoods",
    "Communications": "IT",
}

BANK_OVERRIDE_SYMBOLS = {
    "HDFCBANK", "ICICIBANK", "KOTAKBANK", "AXISBANK", "INDUSINDBK", "FEDERALBNK",
    "IDFCFIRSTB", "AUBANK", "BANDHANBNK", "RBLBANK", "CUB", "KARURVYSYA",
    "YESBANK", "J&KBANK", "UJJIVANSFB", "EQUITASBNK", "CSBBANK", "DCBBANK",
    "SOUTHBANK", "KTKBANK", "TMB", "IDBI",
}
PSU_BANK_SYMBOLS = {
    "SBIN", "BANKBARODA", "PNB", "CANBK", "UNIONBANK", "INDIANB", "BANKINDIA",
    "IOB", "CENTRALBK", "MAHABANK", "UCOBANK",
}
AUTO_SYMBOLS = {
    "M&M", "MARUTI", "TMPV", "BAJAJ-AUTO", "EICHERMOT", "HEROMOTOCO", "TVSMOTOR",
    "ASHOKLEY", "BHARATFORG", "MOTHERSON", "BOSCHLTD", "MRF", "BALKRISIND", "APOLLOTYRE",
    "CEATLTD", "JKTYRE", "EXIDEIND", "ARE&M", "ESCORTS", "ENDURANCE", "SONACOMS",
    "UNOMINDA", "MINDACORP", "SANSERA", "TIINDIA", "CRAFTSMAN", "GABRIEL", "FORCEMOT",
    "HYUNDAI", "OLAELEC", "OLECTRA", "MSUMI", "JBMA",
}
REALTY_SYMBOLS = {
    "DLF", "GODREJPROP", "OBEROIRLTY", "PRESTIGE", "PHOENIXLTD", "LODHA", "BRIGADE",
    "SOBHA", "ANANTRAJ", "SIGNATURE", "HUBTOWN", "SUNTECK", "KOLTEPATIL", "PURVA",
    "MAHLIFE", "ARVSMART", "MAXESTATES", "TARC",
}


def map_sector(symbol, tv_sector):
    if symbol in PSU_BANK_SYMBOLS:
        return "PSU Bank"
    if symbol in BANK_OVERRIDE_SYMBOLS:
        return "Banking"
    if symbol in AUTO_SYMBOLS:
        return "Auto"
    if symbol in REALTY_SYMBOLS:
        return "Realty"
    if tv_sector in TV_SECTOR_TO_NSE:
        return TV_SECTOR_TO_NSE[tv_sector]
    return "Infra & CapGoods"


def fetch_tradingview_universe():
    """Fetch metadata, sector, market cap, and turnover for all NSE stocks via TradingView India Scanner."""
    url = "https://scanner.tradingview.com/india/scan"
    payload = {
        "filter": [
            {"left": "exchange", "operation": "equal", "right": "NSE"},
            {"left": "type", "operation": "equal", "right": "stock"},
            {"left": "close", "operation": "greater", "right": 10},
        ],
        "options": {"lang": "en"},
        "markets": ["india"],
        "columns": [
            "name", "description", "sector", "close", "change",
            "volume", "average_volume_10d_calc", "Value.Traded",
            "market_cap_basic", "SMA200"
        ],
        "sort": {"sortBy": "Value.Traded", "sortOrder": "desc"},
        "range": [0, 2600],
    }
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "User-Agent": USER_AGENT,
            "Content-Type": "text/plain;charset=UTF-8",
            "Accept": "application/json",
        },
        method="POST",
    )
    meta = {}
    cash_candidates = []
    nifty500_set = set(NIFTY_500_SYMBOLS)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for row in data.get("data", []):
            d = row.get("d") or []
            if len(d) < 10:
                continue
            sym = str(d[0] or "").strip().upper()
            if not sym:
                continue
            name = str(d[1] or sym).strip()
            tv_sec = str(d[2] or "").strip()
            close_p = float(d[3]) if d[3] is not None else 0.0
            vol = float(d[5]) if d[5] is not None else 0.0
            avg_vol10 = float(d[6]) if d[6] is not None else 0.0
            val_traded = float(d[7]) if d[7] is not None else 0.0
            mcap = float(d[8]) if d[8] is not None else 0.0
            sma200_tv = d[9]

            avg_turnover_cr = (avg_vol10 * close_p) / 1e7 if (avg_vol10 and close_p) else (val_traded / 1e7)
            mcap_cr = mcap / 1e7 if mcap else 0.0
            meta[sym] = {
                "name": name,
                "tvSector": tv_sec,
                "sector": map_sector(sym, tv_sec),
                "mcapCr": round(mcap_cr, 1),
                "tvTurnoverCr": round(avg_turnover_cr, 2),
                "tvClose": close_p,
            }
            # Pure NSE Cash candidates: outside Nifty 500, liquid, established history (has SMA200), price >= 15
            if (
                sym not in nifty500_set
                and close_p >= 15.0
                and sma200_tv is not None
                and avg_turnover_cr >= 2.0
                and not sym.endswith("-BE")
                and not sym.endswith("-SM")
                and "-" not in sym
            ):
                cash_candidates.append((avg_turnover_cr, sym))
        cash_candidates.sort(key=lambda x: x[0], reverse=True)
        print(f"[tv-scan] Loaded metadata for {len(meta)} NSE equities; {len(cash_candidates)} liquid pure NSE Cash candidates.")
    except Exception as exc:
        print(f"[tv-scan] Warning: TradingView metadata scan failed ({exc}); using fallback NSE Cash seed.")
    return meta, [sym for _, sym in cash_candidates[:180]]


def fetch_yahoo_daily(yahoo_symbol, range_str="2y", retries=2):
    encoded = urllib.parse.quote(yahoo_symbol, safe="")
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}"
        f"?interval=1d&range={range_str}&includePrePost=false"
    )
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            res = payload.get("chart", {}).get("result")
            if not res:
                return None, None
            chart = res[0]
            ts_list = chart.get("timestamp") or []
            quote = (chart.get("indicators", {}).get("quote") or [{}])[0]
            opens = quote.get("open") or []
            highs = quote.get("high") or []
            lows = quote.get("low") or []
            closes = quote.get("close") or []
            vols = quote.get("volume") or []
            bars = []
            seen_dates = set()
            for i, ts in enumerate(ts_list):
                if i >= len(closes) or closes[i] is None:
                    continue
                c = float(closes[i])
                if c <= 0 or math.isnan(c):
                    continue
                o = float(opens[i]) if i < len(opens) and opens[i] is not None else c
                h = float(highs[i]) if i < len(highs) and highs[i] is not None else max(o, c)
                l = float(lows[i]) if i < len(lows) and lows[i] is not None else min(o, c)
                v = int(vols[i]) if i < len(vols) and vols[i] is not None else 0
                dt_str = datetime.datetime.fromtimestamp(int(ts), tz=IST).strftime("%Y-%m-%d")
                if dt_str in seen_dates:
                    # Replace duplicate day (Yahoo sometimes appends live intraday bar for same date)
                    bars[-1] = {
                        "d": dt_str, "t": int(ts),
                        "o": round(o, 2), "h": round(max(h, o, c), 2),
                        "l": round(min(l, o, c), 2), "c": round(c, 2), "v": max(0, v)
                    }
                    continue
                seen_dates.add(dt_str)
                bars.append({
                    "d": dt_str, "t": int(ts),
                    "o": round(o, 2), "h": round(max(h, o, c), 2),
                    "l": round(min(l, o, c), 2), "c": round(c, 2), "v": max(0, v)
                })
            return bars, chart.get("meta") or {}
        except Exception:
            if attempt < retries:
                time.sleep(0.45 * (attempt + 1))
    return None, None


def fetch_yahoo_orb_15m(yahoo_symbol, retries=1):
    """Fetch latest NSE session 09:15-09:30 IST 15m Opening Range High/Low."""
    encoded = urllib.parse.quote(yahoo_symbol, safe="")
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}"
        f"?interval=15m&range=5d&includePrePost=false"
    )
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            res = payload.get("chart", {}).get("result")
            if not res:
                return None
            chart = res[0]
            ts_list = chart.get("timestamp") or []
            quote = (chart.get("indicators", {}).get("quote") or [{}])[0]
            highs = quote.get("high") or []
            lows = quote.get("low") or []
            opens = quote.get("open") or []
            closes = quote.get("close") or []

            bars_15m = []
            for i, ts in enumerate(ts_list):
                if i >= len(closes) or closes[i] is None:
                    continue
                c = float(closes[i])
                if c <= 0 or math.isnan(c):
                    continue
                o = float(opens[i]) if i < len(opens) and opens[i] is not None else c
                h = float(highs[i]) if i < len(highs) and highs[i] is not None else max(o, c)
                l = float(lows[i]) if i < len(lows) and lows[i] is not None else min(o, c)
                dt = datetime.datetime.fromtimestamp(int(ts), tz=IST)
                bars_15m.append({"dt": dt, "d": dt.strftime("%Y-%m-%d"), "h": max(h, o, c), "l": min(l, o, c)})
            if not bars_15m:
                return None

            last_day = bars_15m[-1]["d"]
            session = [b for b in bars_15m if b["d"] == last_day]
            if not session:
                return None
            # Prefer exact 09:15 IST bar; fallback to earliest bar of latest session
            orb_bar = next((b for b in session if b["dt"].hour == 9 and b["dt"].minute == 15), session[0])
            return {
                "orbHigh": round(orb_bar["h"], 2),
                "orbLow": round(orb_bar["l"], 2),
                "orbDate": last_day,
            }
        except Exception:
            if attempt < retries:
                time.sleep(0.35 * (attempt + 1))
    return None


# ── Technical Indicator Math ──────────────────────────────────────────────────

def calc_sma_series(values, period):
    n = len(values)
    out = [None] * n
    if n < period:
        return out
    running = sum(values[:period])
    out[period - 1] = running / period
    for i in range(period, n):
        running += values[i] - values[i - period]
        out[i] = running / period
    return out


def calc_ema_series(values, period):
    n = len(values)
    out = [None] * n
    if n < period:
        return out
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    k = 2.0 / (period + 1.0)
    prev = seed
    for i in range(period, n):
        prev = values[i] * k + prev * (1.0 - k)
        out[i] = prev
    return out


def calc_rsi_series(closes, period=14):
    n = len(closes)
    out = [None] * n
    if n < period + 1:
        return out
    gains = []
    losses = []
    for i in range(1, period + 1):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    out[period] = 100.0 if avg_loss == 0 else 100.0 - (100.0 / (1.0 + avg_gain / avg_loss))
    for i in range(period + 1, n):
        diff = closes[i] - closes[i - 1]
        g = max(diff, 0.0)
        l = max(-diff, 0.0)
        avg_gain = (avg_gain * (period - 1) + g) / period
        avg_loss = (avg_loss * (period - 1) + l) / period
        out[i] = 100.0 if avg_loss == 0 else 100.0 - (100.0 / (1.0 + avg_gain / avg_loss))
    return out


def calc_stoch_rsi_series(rsi_series, stoch_len=14, smooth_k=3, smooth_d=3):
    """Standard TradingView Stochastic RSI(14, 14, 3, 3): %K = SMA(raw, 3), %D = SMA(%K, 3)."""
    n = len(rsi_series)
    raw = [None] * n
    valid_raw = []
    valid_idx = []
    for i in range(n):
        if rsi_series[i] is None or i < stoch_len - 1:
            continue
        window = [v for v in rsi_series[i - stoch_len + 1 : i + 1] if v is not None]
        if len(window) < stoch_len:
            continue
        lo = min(window)
        hi = max(window)
        val = 50.0 if (hi - lo) <= 1e-9 else ((rsi_series[i] - lo) / (hi - lo)) * 100.0
        raw[i] = val
        valid_raw.append(val)
        valid_idx.append(i)

    k_series = [None] * n
    d_series = [None] * n
    if len(valid_raw) >= smooth_k:
        k_vals = calc_sma_series(valid_raw, smooth_k)
        valid_k = []
        valid_k_idx = []
        for idx, kv in zip(valid_idx, k_vals):
            if kv is not None:
                k_series[idx] = kv
                valid_k.append(kv)
                valid_k_idx.append(idx)
        if len(valid_k) >= smooth_d:
            d_vals = calc_sma_series(valid_k, smooth_d)
            for idx, dv in zip(valid_k_idx, d_vals):
                if dv is not None:
                    d_series[idx] = dv
    return k_series, d_series


def calc_macd_series(closes, fast=12, slow=26, signal=9):
    ema_fast = calc_ema_series(closes, fast)
    ema_slow = calc_ema_series(closes, slow)
    n = len(closes)
    macd_line = [None] * n
    valid_macd = []
    valid_indices = []
    for i in range(n):
        if ema_fast[i] is not None and ema_slow[i] is not None:
            v = ema_fast[i] - ema_slow[i]
            macd_line[i] = v
            valid_macd.append(v)
            valid_indices.append(i)
    sig_line = [None] * n
    hist = [None] * n
    if len(valid_macd) >= signal:
        sig_vals = calc_ema_series(valid_macd, signal)
        for idx, sv in zip(valid_indices, sig_vals):
            if sv is not None:
                sig_line[idx] = sv
                hist[idx] = macd_line[idx] - sv
    return macd_line, sig_line, hist


def calc_atr_series(bars, period=14):
    n = len(bars)
    tr = [0.0] * n
    for i in range(n):
        h, l = bars[i]["h"], bars[i]["l"]
        if i == 0:
            tr[i] = h - l
        else:
            pc = bars[i - 1]["c"]
            tr[i] = max(h - l, abs(h - pc), abs(l - pc))
    out = [None] * n
    if n < period:
        return out
    atr = sum(tr[:period]) / period
    out[period - 1] = atr
    for i in range(period, n):
        atr = (atr * (period - 1) + tr[i]) / period
        out[i] = atr
    return out


def calc_supertrend(bars, period=10, multiplier=3.0):
    """Standard Supertrend(10, 3) on daily OHLCV."""
    n = len(bars)
    atr = calc_atr_series(bars, period)
    st_val = [None] * n
    st_dir = [None] * n  # 1 = BULL, -1 = BEAR
    final_upper = [None] * n
    final_lower = [None] * n

    for i in range(n):
        if atr[i] is None:
            continue
        hl2 = (bars[i]["h"] + bars[i]["l"]) / 2.0
        basic_upper = hl2 + multiplier * atr[i]
        basic_lower = hl2 - multiplier * atr[i]
        if i == 0 or final_upper[i - 1] is None:
            final_upper[i] = basic_upper
            final_lower[i] = basic_lower
            st_dir[i] = 1 if bars[i]["c"] >= final_lower[i] else -1
            st_val[i] = final_lower[i] if st_dir[i] == 1 else final_upper[i]
        else:
            prev_c = bars[i - 1]["c"]
            final_upper[i] = (
                basic_upper
                if (basic_upper < final_upper[i - 1] or prev_c > final_upper[i - 1])
                else final_upper[i - 1]
            )
            final_lower[i] = (
                basic_lower
                if (basic_lower > final_lower[i - 1] or prev_c < final_lower[i - 1])
                else final_lower[i - 1]
            )
            prev_dir = st_dir[i - 1]
            if prev_dir == 1:
                if bars[i]["c"] < final_lower[i]:
                    st_dir[i] = -1
                    st_val[i] = final_upper[i]
                else:
                    st_dir[i] = 1
                    st_val[i] = final_lower[i]
            else:
                if bars[i]["c"] > final_upper[i]:
                    st_dir[i] = 1
                    st_val[i] = final_lower[i]
                else:
                    st_dir[i] = -1
                    st_val[i] = final_upper[i]
    return st_val, st_dir


def classify_slope(series, lookback, flat_threshold_pct=0.15):
    """Classify MA slope over lookback bars as rising / flat / declining + % change."""
    if not series or series[-1] is None:
        return "flat", 0.0
    idx_prev = max(0, len(series) - 1 - lookback)
    prev = series[idx_prev]
    curr = series[-1]
    if prev is None or prev == 0:
        return "flat", 0.0
    pct = ((curr - prev) / prev) * 100.0
    if pct > flat_threshold_pct:
        return "rising", round(pct, 2)
    if pct < -flat_threshold_pct:
        return "declining", round(pct, 2)
    return "flat", round(pct, 2)


def pct_return(closes, bars_ago):
    if len(closes) <= bars_ago or closes[-1 - bars_ago] <= 0:
        return 0.0
    return round(((closes[-1] - closes[-1 - bars_ago]) / closes[-1 - bars_ago]) * 100.0, 2)


def evaluate_ma_system(bars, closes, ma9_s, ma10_s, ma20_s, ma44_s, ma50_s, ma200_s, atr14, vol_ratio10, rsi14, macd_val, macd_sig, macd_hist, macd_rising, stoch_k, stoch_d, st_bull, rs_nifty_1m, rs_sector_1m):
    """
    Evaluate all Article Method principles + Proposed NSE Enhancements + 7-Factor 44-MA Confluence for one MA system (SMA or EMA).
    """
    last = bars[-1]
    c = last["c"]
    o = last["o"]
    h = last["h"]
    l = last["l"]

    ma9 = ma9_s[-1]
    ma10 = ma10_s[-1]
    ma20 = ma20_s[-1]
    ma44 = ma44_s[-1]
    ma50 = ma50_s[-1]
    ma200 = ma200_s[-1]

    if any(v is None for v in (ma10, ma20, ma44, ma50, ma200)):
        return None

    slope10, slope10_pct = classify_slope(ma10_s, 5, 0.20)
    slope20, slope20_pct = classify_slope(ma20_s, 5, 0.15)
    slope44, slope44_pct = classify_slope(ma44_s, 10, 0.15)
    slope50, slope50_pct = classify_slope(ma50_s, 10, 0.15)
    slope200, slope200_pct = classify_slope(ma200_s, 20, 0.10)

    above_200 = c > ma200
    above_50 = c > ma50
    above_44 = c > ma44
    above_20 = c > ma20
    above_10 = c > ma10
    ma50_gt_200 = ma50 > ma200
    ma20_gt_50 = ma20 > ma50
    ma10_gt_20 = ma10 > ma20

    # 7-Factor 44-MA Momentum Confluence:
    # 1. Price > 10 MA, 2. Price > 20 MA, 3. Price near 44 MA (-2% to +5.5% or <= 1.5 ATR while >= 0.98 * 44 MA),
    # 4. RSI(14) > 55, 5. MACD > 0, 6. MACD > Signal, 7. StochRSI %K > %D
    dist44_pct = round(((c - ma44) / ma44) * 100.0, 2) if ma44 else 0.0
    near_44 = (-2.0 <= dist44_pct <= 5.5) or (atr14 > 0 and abs(c - ma44) <= 1.5 * atr14 and c >= ma44 * 0.98)
    conf_checks = {
        "above10": above_10,
        "above20": above_20,
        "near44": near_44,
        "rsiGt55": rsi14 > 55.0,
        "macdPos": macd_val > 0.0,
        "macdAboveSig": macd_val > macd_sig,
        "stochRsiBull": stoch_k > stoch_d,
    }
    conf_count = sum(1 for v in conf_checks.values() if v)
    confluence7 = {
        "checks": conf_checks,
        "count": conf_count,
        "full": conf_count == 7,
        "strong": conf_count >= 6,
    }

    # Preferred long structure (Article 4.B): price > rising 10, 20, 50; 50 > 200; 200 rising/flat
    aligned = above_10 and ma10_gt_20 and ma20_gt_50 and ma50_gt_200 and slope50 == "rising" and slope200 != "declining"
    core_uptrend = above_200 and ma50_gt_200 and slope50 == "rising" and slope200 != "declining"

    # 50 DMA health: how many times in last 20 bars did price close below 50 DMA?
    lost50_20d = 0
    for i in range(max(0, len(bars) - 20), len(bars)):
        if ma50_s[i] is not None and bars[i]["c"] < ma50_s[i]:
            lost50_20d += 1

    # Choppy / sideways noise detector (Article Section 5): flat 10/20/50 + frequent crosses over 20 DMA
    crosses_20d = 0
    for i in range(max(1, len(bars) - 15), len(bars)):
        if ma20_s[i] is not None and ma20_s[i - 1] is not None:
            prev_side = bars[i - 1]["c"] >= ma20_s[i - 1]
            curr_side = bars[i]["c"] >= ma20_s[i]
            if prev_side != curr_side:
                crosses_20d += 1
    ma_spread_10_50 = abs(ma10 - ma50) / ma50 * 100.0 if ma50 else 0.0
    is_choppy = (crosses_20d >= 4 and ma_spread_10_50 < 2.2) or (
        slope10 == "flat" and slope20 == "flat" and crosses_20d >= 3
    )

    # Trailing 10 DMA exit status (Article 4.D)
    if c < ma10:
        trail10_status = "CLOSE_BELOW_10"
    elif l < ma10 <= c:
        trail10_status = "INTRADAY_DIP_HELD"
    else:
        trail10_status = "HOLD_ABOVE_10"

    # 9 DMA short trailing reference (Article 4.D)
    reclaimed_9 = bool(ma9 is not None and c > ma9)

    # Extension above 50 DMA in ATR multiples (Article 4.E: ~7 ATR trim zone)
    ext50_atr = round((c - ma50) / atr14, 2) if atr14 > 0 else 0.0
    dist20_pct = round(((c - ma20) / ma20) * 100.0, 2) if ma20 else 0.0
    dist50_pct = round(((c - ma50) / ma50) * 100.0, 2) if ma50 else 0.0
    dist200_pct = round(((c - ma200) / ma200) * 100.0, 2) if ma200 else 0.0
    dist10_pct = round(((c - ma10) / ma10) * 100.0, 2) if ma10 else 0.0

    if ext50_atr >= 7.0:
        ext_zone = "TRIM_7ATR"
    elif ext50_atr >= 4.5:
        ext_zone = "EXTENDED"
    elif ext50_atr >= 0.0:
        ext_zone = "CONSTRUCTIVE"
    elif ext50_atr <= -5.0:
        ext_zone = "OVERSOLD"
    else:
        ext_zone = "BELOW_50"

    # Prior 20-day resistance (excluding today) & recent swing low
    prior_window = bars[-21:-1] if len(bars) >= 21 else bars[:-1]
    prior20_high = max(b["h"] for b in prior_window) if prior_window else h
    prior20_close_high = max(b["c"] for b in prior_window) if prior_window else c
    swing_low_5 = min(b["l"] for b in bars[-5:]) if len(bars) >= 5 else l
    swing_low_10 = min(b["l"] for b in bars[-10:]) if len(bars) >= 10 else l
    high_63 = max(b["h"] for b in bars[-63:]) if len(bars) >= 63 else prior20_high

    # Recent range contraction check (last 3 bars avg range vs ATR14)
    recent3_range = statistics.mean([(b["h"] - b["l"]) for b in bars[-3:]]) if len(bars) >= 3 else (h - l)
    range_contraction_ratio = round(recent3_range / atr14, 2) if atr14 > 0 else 1.0

    # ── Scanner 1: Breakout (Handbook Section 8) ──────────────────────────────
    # Above rising 50 & 200 DMA, 50 > 200, closes above prior 20-day resistance (or fresh 1-2 day breakout)
    fresh_breakout = c > prior20_close_high * 0.998 and (
        bars[-2]["c"] <= prior20_close_high or c >= prior20_high * 0.995
    )
    breakout_vol_ok = vol_ratio10 >= 1.5
    breakout_core = core_uptrend and fresh_breakout and (vol_ratio10 >= 1.2) and ext50_atr < 7.5
    breakout_enhanced = (
        core_uptrend
        and fresh_breakout
        and breakout_vol_ok
        and (55.0 <= rsi14 <= 72.0)
        and macd_hist > 0
        and macd_rising
        and st_bull
    )

    # ── Scanner 2: First Pullback to Rising 20 DMA (Handbook Section 8) ───────
    # Uptrend intact (50 > 200, 50 rising, 20 rising), had meaningful prior advance (> 3.5% above 20 DMA in last 15 bars),
    # now pulling back orderly near rising 20 DMA with smaller ranges or drying volume
    had_prior_advance = False
    for i in range(max(0, len(bars) - 18), len(bars) - 1):
        if ma20_s[i] and bars[i]["h"] >= ma20_s[i] * 1.035:
            had_prior_advance = True
            break
    near_20_dma = (-1.8 <= dist20_pct <= 2.8) or (abs(c - ma20) <= 1.05 * atr14 and c >= ma20 * 0.98)
    orderly_pullback = (range_contraction_ratio <= 0.95) or (vol_ratio10 <= 1.05)
    pullback_20 = (
        core_uptrend
        and slope20 == "rising"
        and above_50
        and had_prior_advance
        and near_20_dma
        and orderly_pullback
        and not is_choppy
        and ext50_atr < 6.0
    )

    # ── Scanner 3: Undercut & Reclaim (Handbook Section 8) ────────────────────
    # Brief undercut below 20 DMA or 50 DMA within last 1-4 bars, followed by decisive close back above
    undercut_ref = None
    day_range = max(h - l, 0.01)
    close_pos = (c - l) / day_range
    if above_200 and slope200 != "declining" and (c > o or close_pos >= 0.55):
        # Check 20 DMA undercut & reclaim
        if c > ma20 and ma20_gt_50:
            undercut_20 = any(
                (bars[i]["l"] < ma20_s[i] or bars[i]["c"] < ma20_s[i])
                for i in range(max(0, len(bars) - 4), len(bars))
                if ma20_s[i] is not None
            )
            was_below_prev = bars[-2]["c"] < (ma20_s[-2] or 0) or l < ma20
            if undercut_20 and was_below_prev:
                undercut_ref = "20 DMA"
        # Check 50 DMA undercut & reclaim
        if undercut_ref is None and c > ma50 and ma50_gt_200:
            undercut_50 = any(
                (bars[i]["l"] < ma50_s[i] or bars[i]["c"] < ma50_s[i])
                for i in range(max(0, len(bars) - 4), len(bars))
                if ma50_s[i] is not None
            )
            was_below_prev = bars[-2]["c"] < (ma50_s[-2] or 0) or l < ma50
            if undercut_50 and was_below_prev:
                undercut_ref = "50 DMA"
    undercut_reclaim = undercut_ref is not None and not is_choppy

    # ── Tightness near Rising 10/20 DMA (Article 4.C) ─────────────────────────
    tight_10_20 = (
        core_uptrend
        and slope10 == "rising"
        and slope20 == "rising"
        and above_20
        and (-0.5 <= dist10_pct <= 2.5 or -0.5 <= dist20_pct <= 2.5)
        and range_contraction_ratio <= 0.78
        and vol_ratio10 <= 0.95
        and not is_choppy
    )

    # Primary setup label
    setups = []
    if breakout_enhanced:
        setups.append("Breakout (Enhanced)")
    elif breakout_core:
        setups.append("Breakout")
    if pullback_20:
        setups.append("First 20-DMA Pullback")
    if undercut_reclaim:
        setups.append(f"Undercut & Reclaim ({undercut_ref})")
    if tight_10_20:
        setups.append("Tight Base (10/20 DMA)")

    primary_setup = setups[0] if setups else ("Extended (7+ ATR)" if ext50_atr >= 7.0 else ("Choppy / Sideways" if is_choppy else ("Uptrend Watchlist" if aligned else ("Below 200 DMA" if not above_200 else "Developing"))))

    # Watchlist qualification (Article Core vs Proposed NSE Enhanced)
    article_qualified = core_uptrend and ma10_gt_20 and ma20_gt_50 and above_50 and not is_choppy
    rsi_in_band = 55.0 <= rsi14 <= 70.0
    macd_ok = macd_hist > 0 and macd_rising
    rs_ok = rs_nifty_1m > 0
    enhanced_qualified = article_qualified and rsi_in_band and macd_ok and st_bull and rs_ok

    # ── Trade Plan Arithmetic (Handbook Section 9) ────────────────────────────
    prev_high = bars[-2]["h"] if len(bars) >= 2 else h
    if breakout_core or breakout_enhanced:
        entry = round(c, 2)
        raw_stop = min(swing_low_5, max(ma20, c - 1.5 * atr14))
    elif pullback_20:
        entry = round(max(c, prev_high), 2)
        raw_stop = min(swing_low_5, ma20 - 0.6 * atr14)
    elif undercut_reclaim:
        entry = round(h, 2)
        raw_stop = min(swing_low_5, l - 0.35 * atr14)
    else:
        entry = round(c, 2)
        raw_stop = min(swing_low_5, c - 1.5 * atr14)

    # Bound stop-loss sensibly: at least 0.7 ATR and at most 2.5 ATR below entry
    min_stop = entry - 2.5 * atr14
    max_stop = entry - 0.7 * atr14
    stop = round(max(min_stop, min(max_stop, raw_stop)), 2)
    if stop >= entry:
        stop = round(entry - max(atr14, entry * 0.03), 2)
    stop = max(0.05, stop)

    risk = round(entry - stop, 2)
    risk_pct = round((risk / entry) * 100.0, 2) if entry > 0 else 0.0
    t1r = round(entry + risk, 2)
    t2r = round(entry + 2.0 * risk, 2)
    t3r = round(entry + 3.0 * risk, 2)
    trim7_price = round(ma50 + 7.0 * atr14, 2)

    # Room to 3-month resistance in R multiples
    resistance = round(max(high_63, prior20_high, t2r if c >= high_63 * 0.99 else high_63), 2)
    room_to_res_r = round((resistance - entry) / risk, 2) if risk > 0 else 0.0

    # ── Transparent Scoring: Article Core (0-100) vs Enhanced (0-100) ─────────
    a_score = 0
    if above_200:
        a_score += 20
    if slope200 == "rising":
        a_score += 10
    elif slope200 == "flat":
        a_score += 5
    if ma50_gt_200 and slope50 == "rising":
        a_score += 18
    elif ma50_gt_200:
        a_score += 8
    if above_50 and lost50_20d == 0:
        a_score += 12
    elif above_50 and lost50_20d <= 3:
        a_score += 6
    if ma10_gt_20 and ma20_gt_50:
        a_score += 15
    if above_10 and slope10 == "rising":
        a_score += 5
    if breakout_core or pullback_20 or undercut_reclaim or tight_10_20:
        a_score += 15
    if not is_choppy:
        a_score += 5
    # Penalty for extreme overextension >= 7 ATR
    if ext50_atr >= 7.0:
        a_score = max(0, a_score - 12)

    enh_bonus = 0
    if rsi_in_band:
        enh_bonus += 22
    elif 50.0 <= rsi14 <= 75.0:
        enh_bonus += 10
    if macd_ok:
        enh_bonus += 22
    elif macd_hist > 0:
        enh_bonus += 10
    if st_bull:
        enh_bonus += 20
    if vol_ratio10 >= 1.5 and (breakout_core or undercut_reclaim):
        enh_bonus += 16
    elif pullback_20 and vol_ratio10 <= 0.95:
        enh_bonus += 16
    elif vol_ratio10 >= 1.1:
        enh_bonus += 8
    if rs_nifty_1m > 0:
        enh_bonus += 12
    if rs_sector_1m > 0:
        enh_bonus += 8

    e_score = int(round(a_score * 0.60 + enh_bonus * 0.40))

    return {
        "ma9": round(ma9, 2) if ma9 is not None else None,
        "ma10": round(ma10, 2),
        "ma20": round(ma20, 2),
        "ma44": round(ma44, 2),
        "ma50": round(ma50, 2),
        "ma200": round(ma200, 2),
        "slopes": {"ma10": slope10, "ma20": slope20, "ma44": slope44, "ma50": slope50, "ma200": slope200},
        "slopePcts": {"ma10": slope10_pct, "ma20": slope20_pct, "ma44": slope44_pct, "ma50": slope50_pct, "ma200": slope200_pct},
        "dist": {"ma10": dist10_pct, "ma20": dist20_pct, "ma44": dist44_pct, "ma50": dist50_pct, "ma200": dist200_pct},
        "aligned": aligned,
        "coreUptrend": core_uptrend,
        "above200": above_200,
        "above50": above_50,
        "above44": above_44,
        "above20": above_20,
        "above10": above_10,
        "confluence7": confluence7,
        "lost50_20d": lost50_20d,
        "crosses20d": crosses_20d,
        "isChoppy": is_choppy,
        "trail10Status": trail10_status,
        "reclaimed9": reclaimed_9,
        "ext50Atr": ext50_atr,
        "extZone": ext_zone,
        "rangeContractRatio": range_contraction_ratio,
        "setups": {
            "breakout": breakout_core or breakout_enhanced,
            "breakoutEnhanced": breakout_enhanced,
            "pullback20": pullback_20,
            "undercutReclaim": undercut_reclaim,
            "undercutRef": undercut_ref,
            "tight1020": tight_10_20,
        },
        "primarySetup": primary_setup,
        "setupTags": setups,
        "articleQualified": article_qualified,
        "enhancedQualified": enhanced_qualified,
        "articleScore": min(100, a_score),
        "enhancedScore": min(100, e_score),
        "plan": {
            "entry": entry,
            "stop": stop,
            "risk": risk,
            "riskPct": risk_pct,
            "t1r": t1r,
            "t2r": t2r,
            "t3r": t3r,
            "trim7Atr": trim7_price,
            "resistance": resistance,
            "roomToResR": room_to_res_r,
        },
    }


def analyze_index(name, yahoo_sym, role):
    bars, _ = fetch_yahoo_daily(yahoo_sym, range_str="2y")
    if not bars or len(bars) < 205:
        return None
    closes = [b["c"] for b in bars]
    sma10 = calc_sma_series(closes, 10)
    sma20 = calc_sma_series(closes, 20)
    sma50 = calc_sma_series(closes, 50)
    sma200 = calc_sma_series(closes, 200)
    ema10 = calc_ema_series(closes, 10)
    ema20 = calc_ema_series(closes, 20)
    ema50 = calc_ema_series(closes, 50)
    ema200 = calc_ema_series(closes, 200)
    atr14_s = calc_atr_series(bars, 14)

    c = closes[-1]
    prev_c = closes[-2]
    chg_pct = round(((c - prev_c) / prev_c) * 100.0, 2) if prev_c else 0.0
    p1m = pct_return(closes, 21)
    p3m = pct_return(closes, 63)
    s200_dir, s200_pct = classify_slope(sma200, 20, 0.10)
    s50_dir, s50_pct = classify_slope(sma50, 10, 0.15)
    e200_dir, e200_pct = classify_slope(ema200, 20, 0.10)
    atr14 = atr14_s[-1] or (c * 0.01)

    return {
        "name": name,
        "yahooSymbol": yahoo_sym,
        "role": role,
        "ltp": round(c, 2),
        "changePct": chg_pct,
        "perf1m": p1m,
        "perf3m": p3m,
        "lastDate": bars[-1]["d"],
        "sma": {
            "ma10": round(sma10[-1], 2),
            "ma20": round(sma20[-1], 2),
            "ma50": round(sma50[-1], 2),
            "ma200": round(sma200[-1], 2),
            "above200": c > sma200[-1],
            "above50": c > sma50[-1],
            "above20": c > sma20[-1],
            "slope200": s200_dir,
            "slope200Pct": s200_pct,
            "slope50": s50_dir,
            "slope50Pct": s50_pct,
            "dist200Pct": round(((c - sma200[-1]) / sma200[-1]) * 100.0, 2),
            "ext50Atr": round((c - sma50[-1]) / atr14, 2) if atr14 else 0.0,
        },
        "ema": {
            "ma10": round(ema10[-1], 2),
            "ma20": round(ema20[-1], 2),
            "ma50": round(ema50[-1], 2),
            "ma200": round(ema200[-1], 2),
            "above200": c > ema200[-1],
            "above50": c > ema50[-1],
            "above20": c > ema20[-1],
            "slope200": e200_dir,
            "slope200Pct": e200_pct,
            "dist200Pct": round(((c - ema200[-1]) / ema200[-1]) * 100.0, 2),
            "ext50Atr": round((c - ema50[-1]) / atr14, 2) if atr14 else 0.0,
        },
    }


def analyze_stock(symbol, tv_meta_map, nifty500_perf1m, nifty500_perf3m, sector_perf1m_map, segment_flags):
    yahoo_sym = f"{symbol}.NS"
    bars, _ = fetch_yahoo_daily(yahoo_sym, range_str="2y", retries=2)
    if not bars or len(bars) < 205:
        return None, None

    closes = [b["c"] for b in bars]
    vols = [b["v"] for b in bars]
    c = closes[-1]
    prev_c = closes[-2]
    chg_pct = round(((c - prev_c) / prev_c) * 100.0, 2) if prev_c else 0.0

    # Indicators shared across SMA & EMA modes
    rsi_s = calc_rsi_series(closes, 14)
    stoch_k_s, stoch_d_s = calc_stoch_rsi_series(rsi_s, 14, 3, 3)
    macd_l, macd_s, macd_h = calc_macd_series(closes, 12, 26, 9)
    atr_s = calc_atr_series(bars, 14)
    st_val_s, st_dir_s = calc_supertrend(bars, 10, 3.0)

    rsi14 = round(rsi_s[-1], 1) if rsi_s[-1] is not None else 50.0
    stoch_k = round(stoch_k_s[-1], 1) if stoch_k_s[-1] is not None else 50.0
    stoch_d = round(stoch_d_s[-1], 1) if stoch_d_s[-1] is not None else 50.0
    stoch_bull = stoch_k > stoch_d
    macd_val = round(macd_l[-1], 2) if macd_l[-1] is not None else 0.0
    macd_sig = round(macd_s[-1], 2) if macd_s[-1] is not None else 0.0
    macd_hist = round(macd_h[-1], 2) if macd_h[-1] is not None else 0.0
    macd_hist_prev = round(macd_h[-2], 2) if len(macd_h) >= 2 and macd_h[-2] is not None else 0.0
    macd_rising = macd_hist > macd_hist_prev
    atr14 = round(atr_s[-1], 2) if atr_s[-1] is not None else round(c * 0.025, 2)
    atr_pct = round((atr14 / c) * 100.0, 2) if c > 0 else 0.0
    st_val = round(st_val_s[-1], 2) if st_val_s[-1] is not None else round(c * 0.95, 2)
    st_bull = bool(st_dir_s[-1] == 1)

    # 10-day average volume (Handbook Section 7 & 8: > 1.5x 10-day average)
    vol_today = vols[-1]
    prev_10_vols = vols[-11:-1] if len(vols) >= 11 else vols[:-1]
    vol_avg10 = int(sum(prev_10_vols) / max(len(prev_10_vols), 1)) if prev_10_vols else max(vol_today, 1)
    vol_ratio10 = round(vol_today / vol_avg10, 2) if vol_avg10 > 0 else 1.0
    avg_turnover_cr = round((vol_avg10 * c) / 1e7, 2)

    meta = tv_meta_map.get(symbol) or {}
    name = meta.get("name") or symbol
    sector = meta.get("sector") or map_sector(symbol, "")
    mcap_cr = meta.get("mcapCr") or 0.0
    if avg_turnover_cr <= 0 and meta.get("tvTurnoverCr"):
        avg_turnover_cr = meta["tvTurnoverCr"]

    p1m = pct_return(closes, 21)
    p3m = pct_return(closes, 63)
    rs_nifty_1m = round(p1m - nifty500_perf1m, 2)
    rs_nifty_3m = round(p3m - nifty500_perf3m, 2)
    sec_p1m = sector_perf1m_map.get(sector, nifty500_perf1m)
    rs_sector_1m = round(p1m - sec_p1m, 2)

    # SMA & EMA Series (including 44 MA)
    sma9_s = calc_sma_series(closes, 9)
    sma10_s = calc_sma_series(closes, 10)
    sma20_s = calc_sma_series(closes, 20)
    sma44_s = calc_sma_series(closes, 44)
    sma50_s = calc_sma_series(closes, 50)
    sma200_s = calc_sma_series(closes, 200)

    ema9_s = calc_ema_series(closes, 9)
    ema10_s = calc_ema_series(closes, 10)
    ema20_s = calc_ema_series(closes, 20)
    ema44_s = calc_ema_series(closes, 44)
    ema50_s = calc_ema_series(closes, 50)
    ema200_s = calc_ema_series(closes, 200)

    sma_eval = evaluate_ma_system(
        bars, closes, sma9_s, sma10_s, sma20_s, sma44_s, sma50_s, sma200_s,
        atr14, vol_ratio10, rsi14, macd_val, macd_sig, macd_hist, macd_rising,
        stoch_k, stoch_d, st_bull, rs_nifty_1m, rs_sector_1m
    )
    ema_eval = evaluate_ma_system(
        bars, closes, ema9_s, ema10_s, ema20_s, ema44_s, ema50_s, ema200_s,
        atr14, vol_ratio10, rsi14, macd_val, macd_sig, macd_hist, macd_rising,
        stoch_k, stoch_d, st_bull, rs_nifty_1m, rs_sector_1m
    )
    if sma_eval is None or ema_eval is None:
        return None, None

    is_fno = symbol in NSE_FNO_SYMBOLS
    is_n500 = segment_flags["nse500"]
    is_ms400 = segment_flags["midsmall400"]
    is_cash = segment_flags["nsecash"]
    cap_tier = "MidSmallcap 400" if is_ms400 else ("Nifty 100" if is_n500 else "NSE Cash")

    # PDH / PDL (Previous Trading Day High / Low) + 15m ORB (09:15-09:30 IST)
    pdh = round(bars[-2]["h"], 2)
    pdl = round(bars[-2]["l"], 2)
    if c > pdh:
        pd_status = "PDH_BREAKOUT"
        pd_dist_pct = round(((c - pdh) / pdh) * 100.0, 2) if pdh else 0.0
    elif c < pdl:
        pd_status = "PDL_BREAKDOWN"
        pd_dist_pct = round(((c - pdl) / pdl) * 100.0, 2) if pdl else 0.0
    else:
        pd_status = "INSIDE_PD"
        pd_dist_pct = round(((c - pdh) / pdh) * 100.0, 2) if pdh else 0.0

    orb_info = fetch_yahoo_orb_15m(yahoo_sym, retries=1)
    if orb_info and orb_info["orbHigh"] > 0 and orb_info["orbLow"] > 0:
        orb_high = orb_info["orbHigh"]
        orb_low = orb_info["orbLow"]
        orb_date = orb_info["orbDate"]
    else:
        # Safe fallback using today's open ± 0.35 * ATR if 15m bar temporarily unavailable
        orb_high = round(min(bars[-1]["h"], max(bars[-1]["o"], bars[-1]["o"] + 0.25 * atr14)), 2)
        orb_low = round(max(bars[-1]["l"], min(bars[-1]["o"], bars[-1]["o"] - 0.25 * atr14)), 2)
        orb_date = bars[-1]["d"]

    if c > orb_high:
        orb_status = "ORB_BULL"
        orb_dist_pct = round(((c - orb_high) / orb_high) * 100.0, 2) if orb_high else 0.0
    elif c < orb_low:
        orb_status = "ORB_BEAR"
        orb_dist_pct = round(((c - orb_low) / orb_low) * 100.0, 2) if orb_low else 0.0
    else:
        orb_status = "INSIDE_ORB"
        orb_dist_pct = 0.0

    if orb_status == "ORB_BULL" and pd_status == "PDH_BREAKOUT":
        orb_pd_conf = "ORB_PDH_BULL"
    elif orb_status == "ORB_BEAR" and pd_status == "PDL_BREAKDOWN":
        orb_pd_conf = "ORB_PDL_BEAR"
    else:
        orb_pd_conf = "NONE"

    orb_pd = {
        "orbHigh": orb_high,
        "orbLow": orb_low,
        "orbDate": orb_date,
        "orbStatus": orb_status,
        "orbDistPct": orb_dist_pct,
        "pdh": pdh,
        "pdl": pdl,
        "pdStatus": pd_status,
        "pdDistPct": pd_dist_pct,
        "confluence": orb_pd_conf,
    }

    record = {
        "symbol": symbol,
        "name": name,
        "sector": sector,
        "capTier": cap_tier,
        "isFnO": is_fno,
        "segments": [k for k, v in segment_flags.items() if v],
        "ltp": round(c, 2),
        "open": bars[-1]["o"],
        "high": bars[-1]["h"],
        "low": bars[-1]["l"],
        "prevClose": round(prev_c, 2),
        "changePct": chg_pct,
        "lastDate": bars[-1]["d"],
        "volume": vol_today,
        "volAvg10": vol_avg10,
        "volRatio10": vol_ratio10,
        "avgTurnoverCr": avg_turnover_cr,
        "mcapCr": mcap_cr,
        "perf1m": p1m,
        "perf3m": p3m,
        "rsNifty1m": rs_nifty_1m,
        "rsNifty3m": rs_nifty_3m,
        "rsSector1m": rs_sector_1m,
        "rsi14": rsi14,
        "stochRsiK": stoch_k,
        "stochRsiD": stoch_d,
        "stochRsiBull": stoch_bull,
        "macd": macd_val,
        "macdSignal": macd_sig,
        "macdHist": macd_hist,
        "macdRising": macd_rising,
        "atr14": atr14,
        "atrPct": atr_pct,
        "supertrend": st_val,
        "supertrendBull": st_bull,
        "orbPd": orb_pd,
        "sma": sma_eval,
        "ema": ema_eval,
    }

    # Compact 120-day (~6 months) OHLCV + MA (10/20/50/200 + 44) + Supertrend series for interactive chart modal
    chart_slice = []
    start_idx = max(0, len(bars) - 120)
    for i in range(start_idx, len(bars)):
        b = bars[i]
        chart_slice.append([
            b["d"],
            b["o"], b["h"], b["l"], b["c"], b["v"],
            round(sma10_s[i], 2) if sma10_s[i] is not None else None,
            round(sma20_s[i], 2) if sma20_s[i] is not None else None,
            round(sma50_s[i], 2) if sma50_s[i] is not None else None,
            round(sma200_s[i], 2) if sma200_s[i] is not None else None,
            round(ema10_s[i], 2) if ema10_s[i] is not None else None,
            round(ema20_s[i], 2) if ema20_s[i] is not None else None,
            round(ema50_s[i], 2) if ema50_s[i] is not None else None,
            round(ema200_s[i], 2) if ema200_s[i] is not None else None,
            round(st_val_s[i], 2) if st_val_s[i] is not None else None,
            1 if st_dir_s[i] == 1 else -1,
            round(sma44_s[i], 2) if sma44_s[i] is not None else None,
            round(ema44_s[i], 2) if ema44_s[i] is not None else None,
        ])

    return record, chart_slice


def compute_segment_breadth(stocks, segment_key):
    subset = [s for s in stocks if segment_key in s["segments"]]
    n = len(subset)
    if n == 0:
        return {}
    out = {
        "count": n,
        "orbPd": {
            "orbBull": sum(1 for s in subset if s.get("orbPd", {}).get("orbStatus") == "ORB_BULL"),
            "orbBear": sum(1 for s in subset if s.get("orbPd", {}).get("orbStatus") == "ORB_BEAR"),
            "pdhBreakout": sum(1 for s in subset if s.get("orbPd", {}).get("pdStatus") == "PDH_BREAKOUT"),
            "pdlBreakdown": sum(1 for s in subset if s.get("orbPd", {}).get("pdStatus") == "PDL_BREAKDOWN"),
            "insidePd": sum(1 for s in subset if s.get("orbPd", {}).get("pdStatus") == "INSIDE_PD"),
            "orbPdhBull": sum(1 for s in subset if s.get("orbPd", {}).get("confluence") == "ORB_PDH_BULL"),
            "orbPdlBear": sum(1 for s in subset if s.get("orbPd", {}).get("confluence") == "ORB_PDL_BEAR"),
        },
    }
    for mode in ("sma", "ema"):
        above200 = sum(1 for s in subset if s[mode]["above200"])
        above50 = sum(1 for s in subset if s[mode]["above50"])
        above20 = sum(1 for s in subset if s[mode]["above20"])
        aligned = sum(1 for s in subset if s[mode]["aligned"])
        breakouts = sum(1 for s in subset if s[mode]["setups"]["breakout"])
        pullbacks = sum(1 for s in subset if s[mode]["setups"]["pullback20"])
        reclaims = sum(1 for s in subset if s[mode]["setups"]["undercutReclaim"])
        tight = sum(1 for s in subset if s[mode]["setups"]["tight1020"])
        trim7 = sum(1 for s in subset if s[mode]["ext50Atr"] >= 7.0)
        choppy = sum(1 for s in subset if s[mode]["isChoppy"])
        conf7_full = sum(1 for s in subset if s[mode].get("confluence7", {}).get("full"))
        conf7_strong = sum(1 for s in subset if s[mode].get("confluence7", {}).get("strong"))
        out[mode] = {
            "pctAbove200": round(above200 / n * 100.0, 1),
            "pctAbove50": round(above50 / n * 100.0, 1),
            "pctAbove20": round(above20 / n * 100.0, 1),
            "pctAligned": round(aligned / n * 100.0, 1),
            "alignedCount": aligned,
            "breakoutCount": breakouts,
            "pullbackCount": pullbacks,
            "reclaimCount": reclaims,
            "tightCount": tight,
            "trim7Count": trim7,
            "choppyCount": choppy,
            "confluence7Full": conf7_full,
            "confluence7Strong": conf7_strong,
        }
    return out


def classify_market_regime(benchmarks, breadth_nse500, sectors):
    """Handbook Section 6: Constructive / Mixed (Range-bound) / Weak."""
    n50 = next((b for b in benchmarks if b["name"] == "Nifty 50"), None)
    n500 = next((b for b in benchmarks if b["name"] == "Nifty 500"), None)
    leading_sectors = sum(1 for s in sectors if s["status"] == "Leading")

    result = {}
    for mode in ("sma", "ema"):
        n50_above200 = bool(n50 and n50[mode]["above200"])
        n500_above200 = bool(n500 and n500[mode]["above200"])
        n500_slope = n500[mode]["slope200"] if n500 else "flat"
        pct50 = (breadth_nse500.get(mode) or {}).get("pctAbove50", 50.0)
        pct200 = (breadth_nse500.get(mode) or {}).get("pctAbove200", 50.0)

        if n50_above200 and n500_above200 and n500_slope == "rising" and pct50 >= 50.0:
            regime = "Constructive"
            action = "Prioritise long setups (breakouts, first 20-DMA pullbacks & reclaims); normal planned risk (0.5%–1.0%)."
            summary = "Broad indices above rising 200 DMA with supportive breadth and sector leadership."
        elif (not n50_above200 and not n500_above200) or (n500_slope == "declining" and pct200 < 40.0):
            regime = "Weak"
            action = "Avoid routine long entries; preserve capital; wait for confirmed follow-through or only take planned short setups."
            summary = "Broad market below 200 DMA with weak breadth; leaders struggling to hold 50 DMA."
        else:
            regime = "Mixed / Range-Bound"
            action = "Trade fewer setups; demand stronger volume & sector confirmation; cut per-trade risk to 0.25%–0.5%."
            summary = "Index near flat 200 DMA or rotating breadth; avoid forcing trades into choppy sideways averages."

        result[mode] = {
            "regime": regime,
            "defaultAction": action,
            "summary": summary,
            "leadingSectors": leading_sectors,
            "totalSectors": len(sectors),
            "nifty50Above200": n50_above200,
            "nifty500Above200": n500_above200,
            "nifty500Slope200": n500_slope,
            "nse500PctAbove50": pct50,
            "nse500PctAbove200": pct200,
        }
    return result


def main():
    t0 = time.time()
    base_dir = os.path.dirname(os.path.abspath(__file__))
    out_data_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(base_dir, "swing_ma_data.json")

    print("[engine] Starting multi-segment NSE Moving Averages Swing Engine...")
    tv_meta_map, tv_cash_list = fetch_tradingview_universe()

    # 1. Fetch Benchmark Indices & Sector Indices
    benchmarks = []
    sectors = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        bm_futs = {pool.submit(analyze_index, name, sym, role): name for name, sym, role in BENCHMARK_INDICES}
        sec_futs = {pool.submit(analyze_index, sec, sym, "Sector Index"): sec for sec, sym in SECTOR_INDICES.items()}
        for fut in concurrent.futures.as_completed(bm_futs):
            res = fut.result()
            if res:
                benchmarks.append(res)
        for fut in concurrent.futures.as_completed(sec_futs):
            res = fut.result()
            if res:
                sectors.append(res)

    bm_order = {name: i for i, (name, _, _) in enumerate(BENCHMARK_INDICES)}
    benchmarks.sort(key=lambda x: bm_order.get(x["name"], 99))

    n500_bm = next((b for b in benchmarks if b["name"] == "Nifty 500"), benchmarks[0] if benchmarks else None)
    n500_p1m = n500_bm["perf1m"] if n500_bm else 0.0
    n500_p3m = n500_bm["perf3m"] if n500_bm else 0.0

    sector_perf1m_map = {}
    for sec in sectors:
        rs1m = round(sec["perf1m"] - n500_p1m, 2)
        rs3m = round(sec["perf3m"] - n500_p3m, 2)
        sec["rsNifty500_1m"] = rs1m
        sec["rsNifty500_3m"] = rs3m
        if sec["sma"]["above50"] and sec["sma"]["above200"] and rs1m > 0:
            sec["status"] = "Leading"
        elif sec["sma"]["above20"] and rs1m > 0:
            sec["status"] = "Improving"
        elif not sec["sma"]["above200"] and rs1m < 0:
            sec["status"] = "Weak"
        else:
            sec["status"] = "Lagging"
        sector_perf1m_map[sec["name"]] = sec["perf1m"]
    sectors.sort(key=lambda x: x["rsNifty500_1m"], reverse=True)
    print(f"[engine] Benchmarks: {len(benchmarks)}, Sectors: {len(sectors)} fetched in {time.time() - t0:.1f}s")

    # 2. Build deduplicated symbol job list with segment memberships
    nifty500_set = set(NIFTY_500_SYMBOLS)
    cash_symbols = tv_cash_list if len(tv_cash_list) >= 80 else [s for s in NSE_CASH_FALLBACK if s not in nifty500_set]

    symbol_jobs = {}
    for sym in NIFTY_500_SYMBOLS:
        is_n100 = sym in NIFTY_100_SYMBOLS
        symbol_jobs[sym] = {
            "nse500": True,
            "midsmall400": not is_n100,
            "nsecash": False,
        }
    for sym in cash_symbols:
        if sym not in symbol_jobs:
            symbol_jobs[sym] = {
                "nse500": False,
                "midsmall400": False,
                "nsecash": True,
            }

    print(f"[engine] Fetching 2Y daily OHLCV for {len(symbol_jobs)} unique NSE symbols...")
    stocks = []
    charts_midsmall400 = {}
    charts_nifty100 = {}
    charts_nsecash = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
        futs = {
            pool.submit(
                analyze_stock, sym, tv_meta_map, n500_p1m, n500_p3m, sector_perf1m_map, segs
            ): sym
            for sym, segs in symbol_jobs.items()
        }
        done_count = 0
        for fut in concurrent.futures.as_completed(futs):
            done_count += 1
            rec, chart_bars = fut.result()
            if rec and chart_bars:
                stocks.append(rec)
                sym = rec["symbol"]
                if "midsmall400" in rec["segments"]:
                    charts_midsmall400[sym] = chart_bars
                elif "nse500" in rec["segments"]:
                    charts_nifty100[sym] = chart_bars
                else:
                    charts_nsecash[sym] = chart_bars
            if done_count % 150 == 0:
                print(f"[engine] Progress: {done_count}/{len(symbol_jobs)} ({len(stocks)} valid) at {time.time() - t0:.1f}s")

    # Sort stocks by enhanced SMA score descending, then turnover
    stocks.sort(key=lambda s: (s["sma"]["enhancedScore"], s["sma"]["articleScore"], s["avgTurnoverCr"]), reverse=True)

    # Compute breadth per segment
    breadth = {
        "midsmall400": compute_segment_breadth(stocks, "midsmall400"),
        "nse500": compute_segment_breadth(stocks, "nse500"),
        "nsecash": compute_segment_breadth(stocks, "nsecash"),
    }
    regime = classify_market_regime(benchmarks, breadth["nse500"], sectors)

    # Embedded fallback charts for top 5 stocks per segment (so charts work even offline via file://)
    embedded_charts = {}
    for seg_key, source_map in (
        ("midsmall400", charts_midsmall400),
        ("nse500", charts_nifty100),
        ("nsecash", charts_nsecash),
    ):
        top_syms = [s["symbol"] for s in stocks if seg_key in s["segments"] and s["symbol"] in source_map][:5]
        for sym in top_syms:
            embedded_charts[sym] = source_map[sym]

    now_ist = datetime.datetime.now(IST)
    last_market_date = n500_bm["lastDate"] if n500_bm else now_ist.strftime("%Y-%m-%d")

    output = {
        "meta": {
            "generatedAtIst": now_ist.strftime("%Y-%m-%d %H:%M:%S IST"),
            "generatedAtIso": now_ist.isoformat(),
            "lastMarketDate": last_market_date,
            "sourceMethod": "Freedom Trades Edition 92 (Vladislav) — 10/20/50/200 DMA Swing Framework + Proposed NSE Enhancements",
            "totalSymbols": len(stocks),
            "segmentCounts": {
                "midsmall400": breadth["midsmall400"].get("count", 0),
                "nse500": breadth["nse500"].get("count", 0),
                "nsecash": breadth["nsecash"].get("count", 0),
            },
            "chartFiles": {
                "midsmall400": "charts_midsmall400.json",
                "nifty100": "charts_nifty100.json",
                "nsecash": "charts_nsecash.json",
            },
        },
        "regime": regime,
        "benchmarks": benchmarks,
        "sectors": sectors,
        "breadth": breadth,
        "stocks": stocks,
        "embeddedCharts": embedded_charts,
    }

    with open(out_data_path, "w", encoding="utf-8") as f:
        json.dump(output, f, separators=(",", ":"))

    # Write per-segment chart files for lazy full-universe charting on GitHub Pages
    for fname, cmap in (
        ("charts_midsmall400.json", charts_midsmall400),
        ("charts_nifty100.json", charts_nifty100),
        ("charts_nsecash.json", charts_nsecash),
    ):
        cpath = os.path.join(base_dir, fname)
        with open(cpath, "w", encoding="utf-8") as f:
            json.dump(cmap, f, separators=(",", ":"))

    elapsed = time.time() - t0
    size_kb = os.path.getsize(out_data_path) / 1024.0
    print(
        f"[engine] DONE in {elapsed:.1f}s -> {out_data_path} ({size_kb:.1f} KB)\n"
        f"  MidSmallcap 400: {breadth['midsmall400'].get('count', 0)} stocks "
        f"(Aligned SMA: {breadth['midsmall400'].get('sma', {}).get('alignedCount', 0)}, "
        f"Breakouts: {breadth['midsmall400'].get('sma', {}).get('breakoutCount', 0)}, "
        f"Pullbacks: {breadth['midsmall400'].get('sma', {}).get('pullbackCount', 0)}, "
        f"Reclaims: {breadth['midsmall400'].get('sma', {}).get('reclaimCount', 0)})\n"
        f"  NSE 500:         {breadth['nse500'].get('count', 0)} stocks "
        f"(Aligned SMA: {breadth['nse500'].get('sma', {}).get('alignedCount', 0)}, "
        f"Breakouts: {breadth['nse500'].get('sma', {}).get('breakoutCount', 0)}, "
        f"Pullbacks: {breadth['nse500'].get('sma', {}).get('pullbackCount', 0)}, "
        f"Reclaims: {breadth['nse500'].get('sma', {}).get('reclaimCount', 0)})\n"
        f"  NSE Cash:        {breadth['nsecash'].get('count', 0)} stocks "
        f"(Aligned SMA: {breadth['nsecash'].get('sma', {}).get('alignedCount', 0)}, "
        f"Breakouts: {breadth['nsecash'].get('sma', {}).get('breakoutCount', 0)}, "
        f"Pullbacks: {breadth['nsecash'].get('sma', {}).get('pullbackCount', 0)}, "
        f"Reclaims: {breadth['nsecash'].get('sma', {}).get('reclaimCount', 0)})\n"
        f"  Market Regime (SMA): {regime['sma']['regime']}"
    )


if __name__ == "__main__":
    main()
