from datetime import datetime
import os
import time
import requests
import pandas as pd
import streamlit as st


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="Rajeev NSE Scanner",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# ============================================================
# FILE PATH
# ============================================================

DATA_FOLDER = "data"
SCANNER_FILE = os.path.join(DATA_FOLDER, "scanner.csv")


# ============================================================
# CSS — SCREENER STYLE
# ============================================================

st.markdown(
    """
<style>
.stApp {
    background-color: #ffffff;
    color: #202124;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

.block-container {
    padding-top: 0.8rem;
    padding-left: 1.2rem;
    padding-right: 1.2rem;
    max-width: 100%;
}

[data-testid="stSidebar"] {
    background-color: #fafafa;
    border-right: 1px solid #e5e7eb;
}

.company-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    border-bottom: 1px solid #e5e7eb;
    padding-bottom: 16px;
    margin-bottom: 18px;
}

.company-title {
    font-size: 40px;
    font-weight: 750;
    color: #202124;
    line-height: 1.1;
}

.symbol-text {
    color: #6b7280;
    font-size: 16px;
    margin-top: 5px;
}

.price-area {
    text-align: right;
}

.price-main {
    font-size: 28px;
    font-weight: 750;
    color: #111827;
}

.price-green {
    color: #188038;
    font-size: 16px;
    font-weight: 750;
}

.price-red {
    color: #d93025;
    font-size: 16px;
    font-weight: 750;
}

.muted {
    color: #6b7280;
    font-size: 14px;
}

.source-badge {
    background: #e8f5e9;
    border: 1px solid #81c784;
    color: #1b5e20;
    font-weight: 700;
    border-radius: 8px;
    padding: 9px 13px;
    display: inline-block;
    margin-bottom: 18px;
}

.warning-badge {
    background: #fff8e1;
    border: 1px solid #ffca28;
    color: #6b4f00;
    font-weight: 700;
    border-radius: 8px;
    padding: 9px 13px;
    display: inline-block;
    margin-bottom: 18px;
}

.section-title {
    color: #111827;
    font-size: 30px;
    font-weight: 750;
    margin-top: 20px;
    margin-bottom: 12px;
}

.ratio-panel {
    border: 1px solid #d9e1f2;
    border-radius: 10px;
    background: #ffffff;
    padding: 26px 34px;
    margin-bottom: 24px;
}

.ratio-box {
    background: #f7f7fb;
    border-radius: 8px;
    padding: 14px 18px;
    min-height: 58px;
    display: flex;
    align-items: center;
    justify-content: space-between;
}

.ratio-plain {
    padding: 8px 4px;
    min-height: 46px;
    display: flex;
    align-items: center;
    justify-content: space-between;
}

.ratio-label {
    color: #657786;
    font-size: 20px;
}

.ratio-value {
    color: #202124;
    font-size: 21px;
    font-weight: 700;
}

div[data-testid="stDataFrame"] {
    border: 1px solid #e5e7eb;
    border-radius: 10px;
}

</style>
""",
    unsafe_allow_html=True,
)


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def clean_symbol(symbol):
    symbol = str(symbol).strip().upper()
    symbol = symbol.replace(".NS", "")
    return symbol


def safe_number(value, default=0.0):
    try:
        if value is None or value == "" or str(value).upper() == "#N/A":
            return default
        value = str(value).replace("%", "").replace(",", "").strip()
        return float(value)
    except Exception:
        return default


def format_inr(value):
    value = safe_number(value, 0)
    if value == 0:
        return "Not Available"
    return f"₹ {value:,.2f}"


def format_number(value):
    value = safe_number(value, 0)
    if value == 0:
        return "Not Available"
    return f"{value:,.0f}"


def format_percent(value):
    value = safe_number(value, 0)
    return f"{value:.2f}%"


def ratio_box(label, value, shaded=True):
    cls = "ratio-box" if shaded else "ratio-plain"
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="ratio-label">{label}</div>
            <div class="ratio-value">{value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def create_nse_session():
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json,text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://www.nseindia.com/",
            "Connection": "keep-alive",
        }
    )

    try:
        session.get("https://www.nseindia.com", timeout=10)
    except Exception:
        pass

    return session


@st.cache_data(ttl=300)
def get_nse_quote(symbol):
    symbol = clean_symbol(symbol)
    session = create_nse_session()

    url = f"https://www.nseindia.com/api/quote-equity?symbol={symbol}"

    try:
        response = session.get(url, timeout=15)

        if response.status_code == 200:
            return response.json(), "OK"

        return {}, f"NSE returned status code {response.status_code}"

    except Exception as e:
        return {}, str(e)


def extract_reliable_nse_data(symbol, old_pe=""):
    data, status = get_nse_quote(symbol)

    if not data:
        return {
            "SYMBOL": clean_symbol(symbol),
            "PE": old_pe,
            "52WH": "",
            "52WL": "",
            "CMP": "",
            "Day %": "",
            "Away 52WL": "",
            "Away 52WH": "",
            "Status": status,
        }

    price_info = data.get("priceInfo", {})
    week_high_low = price_info.get("weekHighLow", {})

    cmp_price = safe_number(price_info.get("lastPrice"))
    day_pct = safe_number(price_info.get("pChange"))
    high_52 = safe_number(week_high_low.get("max"))
    low_52 = safe_number(week_high_low.get("min"))

    if cmp_price and low_52:
        away_52wl = ((cmp_price - low_52) / low_52) * 100
    else:
        away_52wl = 0

    if cmp_price and high_52:
        away_52wh = ((high_52 - cmp_price) / high_52) * 100
    else:
        away_52wh = 0

    return {
        "SYMBOL": clean_symbol(symbol),
        "PE": old_pe,
        "52WH": round(high_52, 2) if high_52 else "",
        "52WL": round(low_52, 2) if low_52 else "",
        "CMP": round(cmp_price, 2) if cmp_price else "",
        "Day %": round(day_pct, 2),
        "Away 52WL": round(away_52wl, 2),
        "Away 52WH": round(away_52wh, 2),
        "Status": "Updated from NSE",
    }


def load_scanner_file():
    if not os.path.exists(SCANNER_FILE):
        return pd.DataFrame(columns=["SYMBOL", "PE", "52WH", "52WL", "CMP", "Day %", "Away 52WL", "Away 52WH"])

    try:
        df = pd.read_csv(SCANNER_FILE)
    except Exception:
        df = pd.read_csv(SCANNER_FILE, sep="\t")

    df.columns = [str(c).strip() for c in df.columns]

    if "SYMBOL" not in df.columns:
        st.error("scanner.csv must contain SYMBOL column.")
        return pd.DataFrame()

    return df


def update_scanner_from_nse(df, max_stocks):
    rows = []

    progress = st.progress(0)
    status_text = st.empty()

    total = min(len(df), max_stocks)

    for i, row in df.head(max_stocks).iterrows():
        symbol = clean_symbol(row.get("SYMBOL", ""))
        old_pe = row.get("PE", row.get("PE ", ""))

        status_text.write(f"Updating {symbol} ({len(rows)+1}/{total})")

        updated = extract_reliable_nse_data(symbol, old_pe)
        rows.append(updated)

        progress.progress((len(rows)) / total)

        time.sleep(0.15)

    progress.empty()
    status_text.empty()

    return pd.DataFrame(rows)


def make_summary_table(symbol, data):
    price_info = data.get("priceInfo", {})
    metadata = data.get("metadata", {})
    security_info = data.get("securityInfo", {})
    industry_info = data.get("industryInfo", {})

    intra_day = price_info.get("intraDayHighLow", {})
    week_high_low = price_info.get("weekHighLow", {})

    cmp_price = safe_number(price_info.get("lastPrice"))
    high_52 = safe_number(week_high_low.get("max"))
    low_52 = safe_number(week_high_low.get("min"))

    if cmp_price and low_52:
        away_52wl = ((cmp_price - low_52) / low_52) * 100
    else:
        away_52wl = 0

    if cmp_price and high_52:
        away_52wh = ((high_52 - cmp_price) / high_52) * 100
    else:
        away_52wh = 0

    rows = [
        {"Field": "Company Name", "Value": metadata.get("companyName", "Not Available"), "Source": "NSE Quote API"},
        {"Field": "NSE Symbol", "Value": metadata.get("symbol", symbol), "Source": "NSE Quote API"},
        {"Field": "ISIN", "Value": metadata.get("isin", "Not Available"), "Source": "NSE Quote API"},
        {"Field": "Industry", "Value": industry_info.get("industry", metadata.get("industry", "Not Available")), "Source": "NSE Quote API"},
        {"Field": "Current Price", "Value": format_inr(cmp_price), "Source": "NSE Quote API"},
        {"Field": "Price Change", "Value": format_inr(price_info.get("change")), "Source": "NSE Quote API"},
        {"Field": "Price Change %", "Value": format_percent(price_info.get("pChange")), "Source": "NSE Quote API"},
        {"Field": "Previous Close", "Value": format_inr(price_info.get("previousClose")), "Source": "NSE Quote API"},
        {"Field": "Open Price", "Value": format_inr(price_info.get("open")), "Source": "NSE Quote API"},
        {"Field": "Day High", "Value": format_inr(intra_day.get("max")), "Source": "NSE Quote API"},
        {"Field": "Day Low", "Value": format_inr(intra_day.get("min")), "Source": "NSE Quote API"},
        {"Field": "VWAP", "Value": format_inr(price_info.get("vwap")), "Source": "NSE Quote API"},
        {"Field": "52W High", "Value": format_inr(high_52), "Source": "NSE Quote API"},
        {"Field": "52W High Date", "Value": week_high_low.get("maxDate", "Not Available"), "Source": "NSE Quote API"},
        {"Field": "52W Low", "Value": format_inr(low_52), "Source": "NSE Quote API"},
        {"Field": "52W Low Date", "Value": week_high_low.get("minDate", "Not Available"), "Source": "NSE Quote API"},
        {"Field": "Away 52W Low", "Value": format_percent(away_52wl), "Source": "Calculated from NSE CMP and 52W Low"},
        {"Field": "Away 52W High", "Value": format_percent(away_52wh), "Source": "Calculated from NSE CMP and 52W High"},
        {"Field": "Total Traded Volume", "Value": format_number(price_info.get("totalTradedVolume")), "Source": "NSE Quote API"},
        {"Field": "Total Traded Value", "Value": format_inr(price_info.get("totalTradedValue")), "Source": "NSE Quote API"},
        {"Field": "Lower Circuit", "Value": format_inr(price_info.get("lowerCP")), "Source": "NSE Quote API"},
        {"Field": "Upper Circuit", "Value": format_inr(price_info.get("upperCP")), "Source": "NSE Quote API"},
        {"Field": "Face Value", "Value": format_inr(security_info.get("faceValue")), "Source": "NSE Quote API"},
        {"Field": "Issued Size", "Value": format_number(security_info.get("issuedSize")), "Source": "NSE Quote API"},
        {"Field": "Last Update Time", "Value": price_info.get("lastUpdateTime", "Not Available"), "Source": "NSE Quote API"},
    ]

    return pd.DataFrame(rows)


# ============================================================
# SIDEBAR
# ============================================================

st.sidebar.title("Rajeev Terminal")
st.sidebar.caption("NSE Auto Updated Scanner")

page = st.sidebar.radio(
    "Page",
    [
        "Single Stock Summary",
        "52W Low Scanner",
    ],
)

st.sidebar.divider()

st.sidebar.info(
    """
    Auto reliable fields:
    CMP, Day %, 52WH, 52WL,
    Away 52WL, Away 52WH.

    PE remains from CSV/manual source.
    """
)


# ============================================================
# PAGE 1 — SINGLE STOCK SUMMARY
# ============================================================

if page == "Single Stock Summary":

    raw_symbol = st.sidebar.text_input(
        "NSE Symbol",
        value="RELIANCE",
        placeholder="Example: RELIANCE, TCS, HDFCBANK",
    )

    symbol = clean_symbol(raw_symbol)

    if st.sidebar.button("Refresh Single Stock", use_container_width=True):
        st.cache_data.clear()

    data, status = get_nse_quote(symbol)

    if not data:
        st.error("NSE data could not be fetched right now.")
        st.write(status)
        st.info("Try again after some time. NSE sometimes blocks automated requests temporarily.")

    else:
        price_info = data.get("priceInfo", {})
        metadata = data.get("metadata", {})
        security_info = data.get("securityInfo", {})

        company_name = metadata.get("companyName", symbol)

        cmp_price = safe_number(price_info.get("lastPrice"))
        change_pct = safe_number(price_info.get("pChange"))

        week_high_low = price_info.get("weekHighLow", {})
        high_52 = safe_number(week_high_low.get("max"))
        low_52 = safe_number(week_high_low.get("min"))

        if cmp_price and low_52:
            away_52wl = ((cmp_price - low_52) / low_52) * 100
        else:
            away_52wl = 0

        if cmp_price and high_52:
            away_52wh = ((high_52 - cmp_price) / high_52) * 100
        else:
            away_52wh = 0

        price_class = "price-green" if change_pct >= 0 else "price-red"

        st.markdown(
            f"""
            <div class="company-header">
                <div>
                    <div class="company-title">{company_name}</div>
                    <div class="symbol-text">NSE Symbol: {symbol}</div>
                </div>
                <div class="price-area">
                    <span class="price-main">{format_inr(cmp_price)}</span>
                    <span class="{price_class}"> {format_percent(change_pct)}</span>
                    <div class="muted">{datetime.now().strftime("%d %b %Y, %I:%M %p")}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            "<div class='source-badge'>Source: NSE Official Quote Data Only</div>",
            unsafe_allow_html=True,
        )

        st.markdown("<div class='section-title'>Summary</div>", unsafe_allow_html=True)

        st.markdown("<div class='ratio-panel'>", unsafe_allow_html=True)

        top1, top2, top3 = st.columns(3)

        with top1:
            ratio_box("Current Price", format_inr(cmp_price), shaded=False)

        with top2:
            ratio_box("High / Low", f"{format_inr(high_52)} / {format_inr(low_52)}", shaded=False)

        with top3:
            ratio_box("Price Change", f"{format_percent(change_pct)}", shaded=False)

        col1, col2, col3 = st.columns(3)

        with col1:
            ratio_box("Previous Close", format_inr(price_info.get("previousClose")))
            ratio_box("Open Price", format_inr(price_info.get("open")), shaded=False)
            ratio_box("Day High", format_inr(price_info.get("intraDayHighLow", {}).get("max")))
            ratio_box("Day Low", format_inr(price_info.get("intraDayHighLow", {}).get("min")), shaded=False)

        with col2:
            ratio_box("52W High", format_inr(high_52))
            ratio_box("52W High Date", week_high_low.get("maxDate", "Not Available"), shaded=False)
            ratio_box("52W Low", format_inr(low_52))
            ratio_box("52W Low Date", week_high_low.get("minDate", "Not Available"), shaded=False)

        with col3:
            ratio_box("Away 52W Low", format_percent(away_52wl))
            ratio_box("Away 52W High", format_percent(away_52wh), shaded=False)
            ratio_box("VWAP", format_inr(price_info.get("vwap")))
            ratio_box("Face Value", format_inr(security_info.get("faceValue")), shaded=False)

        st.markdown("</div>", unsafe_allow_html=True)

        summary_df = make_summary_table(symbol, data)

        st.dataframe(
            summary_df,
            use_container_width=True,
            hide_index=True,
        )


# ============================================================
# PAGE 2 — 52W LOW SCANNER
# ============================================================

elif page == "52W Low Scanner":

    st.title("52W Low Scanner")

    st.markdown(
        "<div class='source-badge'>Scanner auto-updates CMP, Day %, 52WH, 52WL, Away 52WL and Away 52WH from NSE.</div>",
        unsafe_allow_html=True,
    )

    scanner_df = load_scanner_file()

    if scanner_df.empty:
        st.error("scanner.csv not found or empty.")
        st.info("Create file: data/scanner.csv with at least SYMBOL column.")

    else:
        st.sidebar.markdown("### Scanner Settings")

        max_stocks = st.sidebar.number_input(
            "Max stocks to update",
            min_value=10,
            max_value=1000,
            value=min(100, len(scanner_df)),
            step=10,
        )

        auto_update = st.sidebar.checkbox(
            "Auto update from NSE now",
            value=False,
        )

        if auto_update:
            updated_df = update_scanner_from_nse(scanner_df, max_stocks)
        else:
            updated_df = scanner_df.copy()

            updated_df.columns = [str(c).strip() for c in updated_df.columns]

            for col in ["PE", "52WH", "52WL", "CMP", "Day %", "Away 52WL", "Away 52WH"]:
                if col not in updated_df.columns:
                    updated_df[col] = ""

        for col in ["PE", "52WH", "52WL", "CMP", "Day %", "Away 52WL", "Away 52WH"]:
            updated_df[col] = updated_df[col].apply(safe_number)

        min_away_low = st.slider(
            "Maximum Away 52W Low %",
            min_value=0.0,
            max_value=100.0,
            value=10.0,
            step=0.5,
        )

        max_pe = st.slider(
            "Maximum PE",
            min_value=-500.0,
            max_value=300.0,
            value=60.0,
            step=1.0,
        )

        filtered_df = updated_df[
            (updated_df["Away 52WL"] <= min_away_low)
            & (updated_df["PE"] <= max_pe)
        ].copy()

        filtered_df = filtered_df.sort_values(
            by=["Away 52WL", "Away 52WH"],
            ascending=[True, False],
        )

        st.markdown("<div class='section-title'>Filtered Near 52W Low Stocks</div>", unsafe_allow_html=True)

        st.dataframe(
            filtered_df,
            use_container_width=True,
            hide_index=True,
        )

        st.markdown("<div class='section-title'>Full Scanner Data</div>", unsafe_allow_html=True)

        st.dataframe(
            updated_df.sort_values(by="Away 52WL", ascending=True),
            use_container_width=True,
            hide_index=True,
        )

        if auto_update:
            csv_data = updated_df.to_csv(index=False).encode("utf-8")

            st.download_button(
                label="Download Updated Scanner CSV",
                data=csv_data,
                file_name="updated_scanner.csv",
                mime="text/csv",
                use_container_width=True,
            )