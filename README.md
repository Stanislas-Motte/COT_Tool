# Commodities COT Data Analysis

This project loads and visualizes Commitments of Traders (COT) futures data from the CFTC.

## Setup

1. Create and activate virtual environment:
```bash
./setup_env.sh
# or manually:
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. Register Jupyter kernel:
```bash
python -m ipykernel install --user --name=commodities --display-name="Python (commodities)"
```

## Usage

### 1. Load Data into Database

**Option A: Using the notebook**
- Open `explore_data.ipynb`
- Run all cells to load, filter, and export data to SQLite

**Option B: Using the script**
```bash
python load_to_database.py
```

This creates `commodities.db` with the filtered COT data.

### 2. Run Visualization App

General commodity COT app:
```bash
streamlit run app.py
```

Carbon-focused app (CCA, RGGI, WCA, RECs, AECs):
```bash
streamlit run carbon_app.py
```

The general app lets you:
- Select any commodity from the dropdown
- Choose date ranges
- Visualize multiple columns with interactive charts
- View summary statistics and raw data
- Export filtered data as CSV

The carbon app is a single-instrument deep-dive over the carbon and renewable
credit families from the COT data. For each family you can:
- Aggregate across all vintages, overlay vintages, or drill into one vintage
- Inspect open interest, gross long/short by trader category, net positioning,
  and share of open interest
- See a latest-snapshot table with week-over-week deltas
- Export the filtered raw rows as CSV

## Files

- `explore_data.ipynb` - Jupyter notebook for data exploration and filtering
- `load_to_database.py` - Script to load Excel files into SQLite database
- `app.py` - Streamlit web app for general commodity COT visualization
- `carbon_app.py` - Streamlit web app focused on carbon-related instruments
- `carbon_registry.py` - Registry of carbon instrument families (CCA, RGGI, WCA, RECs, AECs)
- `commodities.db` - SQLite database (created after running load script)
- `requirements.txt` - Python dependencies
