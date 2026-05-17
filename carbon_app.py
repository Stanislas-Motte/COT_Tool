"""
Carbon Markets COT Visualization.

Standalone Streamlit app for deep-diving into a single carbon-related COT
instrument family at a time: California Carbon Allowances (CCA), Regional
Greenhouse Gas Initiative (RGGI) allowances, Washington Carbon Allowances
(WCA), and various state Renewable Energy Certificates (RECs) and Alternative
Energy Credits (AECs).

Reads from the existing `commodities.db` populated by `load_to_database.py`.

Run with:
    streamlit run carbon_app.py
"""

import sqlite3
from typing import List, Optional

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from carbon_registry import get_family, get_vintages_for_family, list_families
from column_mapping import get_short_name


DB_PATH = 'commodities.db'


# Trader category metadata. Each entry maps a UI label to the COT columns that
# describe gross long / short positioning and percentage-of-OI for that trader
# class.
TRADER_CATEGORIES = {
    'Money Manager': {
        'long_col': 'M_Money_Positions_Long_ALL',
        'short_col': 'M_Money_Positions_Short_ALL',
        'pct_long_col': 'Pct_of_OI_M_Money_Long_All',
        'pct_short_col': 'Pct_of_OI_M_Money_Short_All',
        'color': '#1f77b4',
    },
    'Producer/Merchant': {
        'long_col': 'Prod_Merc_Positions_Long_ALL',
        'short_col': 'Prod_Merc_Positions_Short_ALL',
        'pct_long_col': 'Pct_of_OI_Prod_Merc_Long_All',
        'pct_short_col': 'Pct_of_OI_Prod_Merc_Short_All',
        'color': '#2ca02c',
    },
    'Swap Dealer': {
        'long_col': 'Swap_Positions_Long_All',
        'short_col': 'Swap__Positions_Short_All',
        'pct_long_col': 'Pct_of_OI_Swap_Long_All',
        'pct_short_col': 'Pct_of_OI_Swap_Short_All',
        'color': '#ff7f0e',
    },
    'Other Reportable': {
        'long_col': 'Other_Rept_Positions_Long_ALL',
        'short_col': 'Other_Rept_Positions_Short_ALL',
        'pct_long_col': None,  # Not provided in COT data
        'pct_short_col': None,
        'color': '#9467bd',
    },
    'Non-Reportable': {
        'long_col': 'NonRept_Positions_Long_All',
        'short_col': 'NonRept_Positions_Short_All',
        'pct_long_col': None,
        'pct_short_col': None,
        'color': '#8c564b',
    },
}

DATE_COL = 'As_of_Date_In_Form_YYMMDD'
OI_COL = 'Open_Interest_All'

# Numeric COT columns that should be summed when aggregating across vintages.
NUMERIC_SUM_COLS = [
    OI_COL,
    'Prod_Merc_Positions_Long_ALL',
    'Prod_Merc_Positions_Short_ALL',
    'Swap_Positions_Long_All',
    'Swap__Positions_Short_All',
    'Swap__Positions_Spread_All',
    'M_Money_Positions_Long_ALL',
    'M_Money_Positions_Short_ALL',
    'M_Money_Positions_Spread_ALL',
    'Other_Rept_Positions_Long_ALL',
    'Other_Rept_Positions_Short_ALL',
    'Other_Rept_Positions_Spread_ALL',
    'Tot_Rept_Positions_Long_All',
    'Tot_Rept_Positions_Short_All',
    'NonRept_Positions_Long_All',
    'NonRept_Positions_Short_All',
]


# ---------------------------------------------------------------------------
# Data access
# ---------------------------------------------------------------------------

if hasattr(st, 'cache_data'):
    cache_data = st.cache_data
else:
    cache_data = st.cache  # Fallback for older Streamlit


@cache_data
def load_family_data(commodities: tuple, exchange: str) -> pd.DataFrame:
    """Fetch all COT rows for the given commodities on the given exchange."""
    if not commodities:
        return pd.DataFrame()

    placeholders = ','.join(['?'] * len(commodities))
    query = f"""
    SELECT *
    FROM cot_data
    WHERE Commodity_Name IN ({placeholders})
      AND Exchange_Name = ?
    ORDER BY {DATE_COL}, Commodity_Name
    """
    params = list(commodities) + [exchange]
    conn = sqlite3.connect(DB_PATH)
    try:
        df = pd.read_sql_query(query, conn, params=params)
    finally:
        conn.close()

    if DATE_COL in df.columns:
        df[DATE_COL] = pd.to_datetime(df[DATE_COL], errors='coerce')
    return df


def aggregate_across_vintages(df: pd.DataFrame) -> pd.DataFrame:
    """Sum numeric COT columns by date, then re-derive %OI from the aggregates.

    Percentages cannot be summed directly across vintages; they must be
    recomputed from aggregated longs/shorts divided by aggregated OI.
    """
    if df.empty:
        return df

    sum_cols = [c for c in NUMERIC_SUM_COLS if c in df.columns]
    grouped = df.groupby(DATE_COL, as_index=False)[sum_cols].sum()

    if OI_COL in grouped.columns:
        oi = grouped[OI_COL].replace(0, np.nan)
        for cat in TRADER_CATEGORIES.values():
            if cat['pct_long_col'] and cat['long_col'] in grouped.columns:
                grouped[cat['pct_long_col']] = (grouped[cat['long_col']] / oi) * 100
            if cat['pct_short_col'] and cat['short_col'] in grouped.columns:
                grouped[cat['pct_short_col']] = (grouped[cat['short_col']] / oi) * 100

    return grouped


# ---------------------------------------------------------------------------
# Chart helpers
# ---------------------------------------------------------------------------

def _layout(fig: go.Figure, title: str, yaxis_title: str) -> go.Figure:
    fig.update_layout(
        title=title,
        xaxis=dict(title='Date', showgrid=True, gridcolor='rgba(128,128,128,0.2)'),
        yaxis=dict(title=yaxis_title, showgrid=True, gridcolor='rgba(128,128,128,0.2)'),
        hovermode='x unified',
        height=420,
        margin=dict(l=60, r=40, t=50, b=60),
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    return fig


def render_open_interest_chart(
    df_by_series: List[tuple],
    title: str = 'Open Interest',
) -> go.Figure:
    """df_by_series is a list of (label, dataframe) where each df has DATE_COL and OI_COL."""
    fig = go.Figure()
    for label, df in df_by_series:
        if df.empty or OI_COL not in df.columns:
            continue
        fig.add_trace(go.Scatter(
            x=np.array(df[DATE_COL].values),
            y=df[OI_COL],
            mode='lines',
            name=label,
            line=dict(width=2),
        ))
    return _layout(fig, title, 'Open Interest (contracts)')


def render_gross_positioning_chart(df: pd.DataFrame, categories: List[str]) -> go.Figure:
    fig = go.Figure()
    for cat_name in categories:
        cat = TRADER_CATEGORIES[cat_name]
        if cat['long_col'] in df.columns:
            fig.add_trace(go.Scatter(
                x=np.array(df[DATE_COL].values),
                y=df[cat['long_col']],
                mode='lines',
                name=f'{cat_name} Long',
                line=dict(width=2, color=cat['color']),
            ))
        if cat['short_col'] in df.columns:
            fig.add_trace(go.Scatter(
                x=np.array(df[DATE_COL].values),
                y=df[cat['short_col']],
                mode='lines',
                name=f'{cat_name} Short',
                line=dict(width=2, color=cat['color'], dash='dash'),
            ))
    return _layout(fig, 'Gross positioning (Long & Short)', 'Contracts')


def render_net_positioning_chart(df: pd.DataFrame, categories: List[str]) -> go.Figure:
    fig = go.Figure()
    for cat_name in categories:
        cat = TRADER_CATEGORIES[cat_name]
        if cat['long_col'] in df.columns and cat['short_col'] in df.columns:
            net = df[cat['long_col']] - df[cat['short_col']]
            fig.add_trace(go.Scatter(
                x=np.array(df[DATE_COL].values),
                y=net,
                mode='lines',
                name=f'{cat_name} Net',
                line=dict(width=2, color=cat['color']),
            ))
    fig.add_hline(y=0, line=dict(color='rgba(128,128,128,0.5)', width=1, dash='dot'))
    return _layout(fig, 'Net positioning (Long − Short)', 'Net contracts')


def render_pct_oi_chart(df: pd.DataFrame, categories: List[str]) -> go.Figure:
    """Stacked area of long & short positioning as % of open interest."""
    fig = go.Figure()
    for cat_name in categories:
        cat = TRADER_CATEGORIES[cat_name]
        if cat['pct_long_col'] and cat['pct_long_col'] in df.columns:
            fig.add_trace(go.Scatter(
                x=np.array(df[DATE_COL].values),
                y=df[cat['pct_long_col']],
                mode='lines',
                name=f'{cat_name} Long %OI',
                line=dict(width=1.5, color=cat['color']),
                stackgroup='long',
            ))
        if cat['pct_short_col'] and cat['pct_short_col'] in df.columns:
            fig.add_trace(go.Scatter(
                x=np.array(df[DATE_COL].values),
                y=-df[cat['pct_short_col']],
                mode='lines',
                name=f'{cat_name} Short %OI',
                line=dict(width=1.5, color=cat['color'], dash='dash'),
                stackgroup='short',
            ))
    fig.add_hline(y=0, line=dict(color='rgba(128,128,128,0.5)', width=1))
    return _layout(fig, '% of Open Interest (Long stacked above, Short below)', '% of OI')


# ---------------------------------------------------------------------------
# Snapshot helpers
# ---------------------------------------------------------------------------

def build_snapshot(df: pd.DataFrame) -> Optional[pd.DataFrame]:
    """Latest-row snapshot plus WoW deltas for headline metrics."""
    if df.empty or DATE_COL not in df.columns:
        return None

    df_sorted = df.sort_values(DATE_COL)
    latest = df_sorted.iloc[-1]
    prior = df_sorted.iloc[-2] if len(df_sorted) >= 2 else None

    def fmt_delta(curr, prev):
        if prev is None or pd.isna(prev) or pd.isna(curr):
            return None
        return curr - prev

    rows = []
    rows.append({
        'Metric': 'Open Interest',
        'Latest': latest.get(OI_COL),
        'WoW Δ': fmt_delta(latest.get(OI_COL), prior.get(OI_COL) if prior is not None else None),
    })
    for cat_name, cat in TRADER_CATEGORIES.items():
        long_v = latest.get(cat['long_col'])
        short_v = latest.get(cat['short_col'])
        if pd.isna(long_v) or pd.isna(short_v):
            continue
        net = long_v - short_v
        prior_net = None
        if prior is not None:
            p_long = prior.get(cat['long_col'])
            p_short = prior.get(cat['short_col'])
            if not pd.isna(p_long) and not pd.isna(p_short):
                prior_net = p_long - p_short
        rows.append({
            'Metric': f'{cat_name} Net',
            'Latest': net,
            'WoW Δ': fmt_delta(net, prior_net),
        })
    snapshot = pd.DataFrame(rows)
    snapshot['As-of Date'] = latest[DATE_COL].strftime('%Y-%m-%d') if not pd.isna(latest[DATE_COL]) else ''
    return snapshot


# ---------------------------------------------------------------------------
# Streamlit app
# ---------------------------------------------------------------------------

st.set_page_config(page_title='Carbon Markets COT', layout='wide')

st.title('🌿 Carbon Markets — COT Positioning')
st.caption(
    'Commitments of Traders positioning for Carbon Allowances (CCA, RGGI, WCA) '
    'and Renewable Energy / Alternative Energy Credits (RECs, AECs).'
)

# --- Sidebar ----------------------------------------------------------------
st.sidebar.header('Filters')

families = list_families()
family_options = {f['display_name']: f['family_id'] for f in families}

# Group label injected into the dropdown for visual clustering.
grouped_labels: List[str] = []
last_kind = None
for f in families:
    if f['instrument_kind'] != last_kind:
        grouped_labels.append(f"— {f['instrument_kind']}s —")
        last_kind = f['instrument_kind']
    grouped_labels.append(f['display_name'])

selected_label = st.sidebar.selectbox(
    'Instrument family',
    options=grouped_labels,
    index=next((i for i, lbl in enumerate(grouped_labels) if not lbl.startswith('—')), 0),
)

if selected_label.startswith('—'):
    st.sidebar.warning('Pick a specific instrument family, not the group header.')
    st.stop()

family_id = family_options[selected_label]
family = get_family(family_id)
vintages = get_vintages_for_family(family_id)

# Vintage selection.
vintage_mode = st.sidebar.radio(
    'Vintage handling',
    options=['All vintages aggregated', 'Per-vintage overlay', 'Single vintage'],
    index=0,
)

selected_commodities: List[str]
single_vintage_label: Optional[str] = None
if vintage_mode == 'Single vintage':
    vintage_labels = [
        f"{v['commodity_name']}  (vintage {v['vintage_year']})" if v['vintage_year']
        else v['commodity_name']
        for v in vintages
    ]
    single_vintage_label = st.sidebar.selectbox('Vintage', options=vintage_labels)
    idx = vintage_labels.index(single_vintage_label)
    selected_commodities = [vintages[idx]['commodity_name']]
else:
    selected_commodities = [v['commodity_name'] for v in vintages]

# Trader categories.
selected_categories = st.sidebar.multiselect(
    'Trader categories',
    options=list(TRADER_CATEGORIES.keys()),
    default=['Money Manager', 'Producer/Merchant', 'Swap Dealer'],
)

# --- Load data --------------------------------------------------------------
raw = load_family_data(tuple(family['commodities']), family['exchange'])

if raw.empty:
    st.warning(
        f"No data found in `{DB_PATH}` for **{family['display_name']}**. "
        'Make sure `load_to_database.py` has been run and the COT files include this instrument.'
    )
    st.stop()

# Narrow to the contracts the user selected (e.g., single vintage).
data = raw[raw['Commodity_Name'].isin(selected_commodities)].copy()

if data.empty:
    st.warning('No rows for the selected vintage.')
    st.stop()

# Date range.
min_date = data[DATE_COL].min()
max_date = data[DATE_COL].max()
date_range = st.sidebar.date_input(
    'Date range',
    value=(min_date.date(), max_date.date()),
    min_value=min_date.date(),
    max_value=max_date.date(),
)
if isinstance(date_range, tuple) and len(date_range) == 2:
    data = data[
        (data[DATE_COL] >= pd.Timestamp(date_range[0]))
        & (data[DATE_COL] <= pd.Timestamp(date_range[1]))
    ]

if data.empty:
    st.warning('No rows in the selected date range.')
    st.stop()

# --- Header card ------------------------------------------------------------
st.subheader(family['display_name'])
c1, c2, c3, c4 = st.columns(4)
c1.metric('Program', family['program'])
c2.metric('Jurisdiction', family['jurisdiction'])
c3.metric('Exchange', family['exchange'])
c4.metric(
    'Vintages in family',
    f"{len(vintages)}"
    + (f" • showing 1" if vintage_mode == 'Single vintage' else ''),
)

st.caption(
    f"Reporting: {data[DATE_COL].min().strftime('%Y-%m-%d')} → "
    f"{data[DATE_COL].max().strftime('%Y-%m-%d')}  •  "
    f"{len(data)} weekly rows across {data['Commodity_Name'].nunique()} contract(s)"
)

# --- Build the series we'll chart -------------------------------------------
if vintage_mode == 'Per-vintage overlay':
    per_vintage_frames = []
    for commodity, sub in data.groupby('Commodity_Name'):
        sub = sub.sort_values(DATE_COL).reset_index(drop=True)
        per_vintage_frames.append((commodity, sub))
    # For positioning charts we still need a single aggregated frame.
    aggregated = aggregate_across_vintages(data)
else:
    aggregated = aggregate_across_vintages(data) if vintage_mode == 'All vintages aggregated' \
        else data.sort_values(DATE_COL).reset_index(drop=True)
    per_vintage_frames = [(selected_label if vintage_mode == 'All vintages aggregated'
                           else selected_commodities[0], aggregated)]

# --- Chart 1: Open Interest -------------------------------------------------
st.markdown('### Open Interest')
st.plotly_chart(
    render_open_interest_chart(per_vintage_frames),
    use_container_width=True,
)

# --- Chart 2: Gross positioning --------------------------------------------
st.markdown('### Trader positioning — gross long & short')
if selected_categories:
    st.plotly_chart(
        render_gross_positioning_chart(aggregated, selected_categories),
        use_container_width=True,
    )
else:
    st.info('Select at least one trader category in the sidebar to render positioning charts.')

# --- Chart 3: Net positioning ----------------------------------------------
if selected_categories:
    st.markdown('### Net positioning')
    st.plotly_chart(
        render_net_positioning_chart(aggregated, selected_categories),
        use_container_width=True,
    )

# --- Chart 4: % of OI -------------------------------------------------------
if selected_categories:
    st.markdown('### Share of Open Interest')
    pct_categories = [c for c in selected_categories
                      if TRADER_CATEGORIES[c]['pct_long_col'] is not None]
    if pct_categories:
        st.plotly_chart(
            render_pct_oi_chart(aggregated, pct_categories),
            use_container_width=True,
        )
        skipped = set(selected_categories) - set(pct_categories)
        if skipped:
            st.caption(
                f"Note: % of OI is not reported for: {', '.join(sorted(skipped))}."
            )
    else:
        st.caption('No % of OI data is reported for the selected trader categories.')

# --- Snapshot ---------------------------------------------------------------
st.markdown('### Latest snapshot')
snapshot = build_snapshot(aggregated)
if snapshot is not None:
    st.dataframe(
        snapshot.style.format({'Latest': '{:,.0f}', 'WoW Δ': '{:,.0f}'}, na_rep='—'),
        use_container_width=True,
        hide_index=True,
    )

# --- Raw data + export ------------------------------------------------------
st.markdown('### Raw data')

display_df = data.copy()
display_df = display_df.rename(columns={c: get_short_name(c) for c in display_df.columns})
st.dataframe(display_df, use_container_width=True, height=320)

csv = data.to_csv(index=False).encode('utf-8')
fname = f"{family_id}_{vintage_mode.replace(' ', '_').lower()}.csv"
st.download_button('Download CSV', data=csv, file_name=fname, mime='text/csv')
