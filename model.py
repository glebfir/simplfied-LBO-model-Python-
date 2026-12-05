import pandas as pd
import yfinance as yf

YEAR = 2023 #given year we are looking at
FX_KRW = 1306.0 #average exchange rate in YEAR 

aapl = yf.Ticker("AAPL") #in USD 
samsung = yf.Ticker("005930.KS") #samsuns ticket is in KRW 


def find_col(df, year):
    for c in df.columns: #iterating over every column in the dataframe
        if c.year == year and df[c].notna().any():
            return c
    raise LookupError(f"no data for {year}; have {[c.year for c in df.columns]}")


def grab(df, names, col, required=True): #looking at sepcific columns from col 
    for name in names:
        if name in df.index and pd.notna(df.loc[name, col]):
            return df.loc[name, col]
    if required:
        raise KeyError(f"missing all of {names}")
    return None


# LBO assumptions 
HOLD = 5 #in years before the exit 
GROWTH = 0.05 #annual growth rate of EBITDA
DEBT_PCT = 0.50 #percentage of enterprise value financed by debt
RATE = 0.06 #annual interest rate on debt
FCF_PCT = 0.50 #percentage of EBITDA converted to free cash flow


def lbo_returns(ebitda, mult): #lbo calculation based on assumptions
    entry_ev = ebitda * mult
    debt = entry_ev * DEBT_PCT
    equity_in = entry_ev - debt

    for i in range(HOLD):
        ebitda_i = ebitda * (1 + GROWTH) ** (i + 1)
        fcf = ebitda_i * FCF_PCT - debt * RATE
        debt -= fcf

    exit_ev = ebitda * (1 + GROWTH) ** HOLD * mult
    moic = (exit_ev - debt) / equity_in
    irr = moic ** (1.0 / HOLD) - 1 if moic > 0 else -1.0 #annualised return 
    return moic, irr


def analyse(name, tkr, fx=1.0): #retreive financial data and calculations 
    inc = tkr.income_stmt
    bs = tkr.balance_sheet
    ic = find_col(inc, YEAR)
    bc = find_col(bs, YEAR)

    rev = grab(inc, ["Total Revenue"], ic)
    ni = grab(inc, ["Net Income"], ic)

    # not all tickers report EBITDA directly
    ebitda = grab(inc, ["EBITDA"], ic, required=False)
    if ebitda is None:
        ebitda = grab(inc, ["Operating Income"], ic) + grab(inc, ["Reconciled Depreciation"], ic)

    debt = grab(bs, ["Total Debt"], bc)
    cash = grab(bs, ["Cash Cash Equivalents And Short Term Investments"], bc)
    mi = grab(bs, ["Minority Interest"], bc, required=False) or 0
    shs = grab(bs, ["Ordinary Shares Number"], bc)
      
    end = bc + pd.Timedelta(days=1) #yfinances end is exclusive so had shift it a day forward 
    px = tkr.history(start=end - pd.Timedelta(days=10), end=end, auto_adjust=False)
    price = px["Close"].iloc[-1]

    mcap = price * shs
    ev = mcap + debt - cash + mi
    mult = ev / ebitda
    moic, irr = lbo_returns(ebitda, mult)

    def bn(x):
        return round(x / fx / 1e9, 2)

    return {
        "Company": name,
        "Period End": bc.date(),
        "EBITDA ($bn)": bn(ebitda),
        "Revenue ($bn)": bn(rev),
        "Net Income ($bn)": bn(ni),
        "Enterprise Value ($bn)": bn(ev),
        "EBITDA Margin (%)": round(ebitda / rev * 100, 1),
        "Net Income Margin (%)": round(ni / rev * 100, 1),
        "EV/EBITDA (x)": round(mult, 1),
        "LBO MOIC (x)": round(moic, 2),       
        "LBO IRR (%)": round(irr * 100, 1),
    }



if __name__ == "__main__":
    df = pd.DataFrame([
        analyse("Apple", aapl),
        analyse("Samsung", samsung, FX_KRW),
    ]).set_index("Company")
    print(df.T) #set to transpose to read in terminal better


#html output 
caption = f"{YEAR} Valuation Metrics Comparison (Sourced from yfinance)"
caption_html = f"<caption style='caption-side: top; text-align: center; font-weight: bold; font-size: 1.2em;'>{caption}</caption>"
html_table = df.to_html()
html_table = html_table.replace('<table border="1" class="dataframe">',
                                f'<table border="1" class="dataframe">{caption_html}')
 
html_path = f"valuation_metrics_{YEAR}.html"
with open(html_path, "w") as f:
    f.write(html_table)
 
webbrowser.open("file://" + os.path.realpath(html_path)
