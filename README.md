# Wizard of The Inventory

Wizard of The Inventory is a Streamlit prototype for small shop owners who want simple inventory forecasting without needing forecasting or data science skills.

The user uploads sales history, confirms the column mapping, reviews data quality, sets practical inventory rules, then receives graphs, forecast ranges, reorder quantities, and a plain-language NLG report. The app works with deterministic forecasting by default and can optionally use Gemini to polish the generated report or estimate cautious external context growth.

## What the Prototype Shows

- CSV upload and editable time-series sales table
- Flexible column mapping for different CSV exports
- Wide stock-table conversion when products are rows and dates are columns
- Monthly or weekly aggregation from daily or weekly rows
- Data quality checks before forecasting
- Forecast method selection using simple backtesting where enough history exists
- Forecast uncertainty ranges, not just one forecast line
- Lead time, pack size, stock-on-order, and budget-aware inventory rules
- Fast-mover and slow/dead-stock summaries
- Ask Wizard of The Inventory question answering over computed inventory facts
- Optional Gemini context-growth estimate from shop location, shop type, product list, and local notes
- Safety stock and reorder recommendations
- Interactive sales and forecast charts
- Owner-friendly NLG report
- Optional Gemini report rewriting
- Downloadable forecast table and report

## Run Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Gemini API Key

Gemini is optional. The prototype works without it, but a key enables context-growth estimation and LLM-polished reports.

For quick testing, paste the key into the `Gemini API key` field in the app sidebar.

For a saved local key, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and replace the placeholder:

```toml
GEMINI_API_KEY = "your-key-here"
```

You can also set `GEMINI_API_KEY` as an environment variable. Do not commit a real key.

## Streamlit Community Cloud

1. Push this folder to a GitHub repository.
2. Create a new Streamlit app.
3. Set the main file path to `app.py`.
4. Add secrets only if you want Gemini report polishing.

Example Streamlit secret:

```toml
GEMINI_API_KEY = "your-key-here"
```

## CSV Format

Recommended time-series table:

- `date`: sale date, from `YYYY-01-01` to `YYYY-12-31`
- `item`: product or SKU name
- `units_sold`: number of units sold on that date

The app now includes a mapping step, so exact column names are flexible. Weekly display can use daily rows grouped into Monday-to-Sunday totals, or already-weekly rows.

Optional columns:

- `current_stock`: latest stock on hand for the item
- `unit_cost`: purchase cost per unit
- `unit_price`: selling price per unit

The app also recognises common alternatives such as `product`, `sku`, `quantity`, `stock_on_hand`, `price`, `cost`, `revenue`, and `sales_value`. If a file contains revenue instead of physical unit counts, the app forecasts sales value and avoids exact reorder quantities unless unit estimation is explicitly selected.

## Wide Stock Tables

Some inventory files store products as rows and dates as columns, where each cell is remaining stock. Wizard of The Inventory can convert this format into estimated sales:

- stock decreases become estimated units sold
- stock increases are treated as restock events
- the latest stock value becomes the current stock count

This supports prototype files such as a 30-day stock table without forcing the user to manually reshape the CSV.

## Optional Demo Dataset

The bundled Walmart-style data is only a demonstration dataset for testing import flexibility. It is not the intended product direction; the product should work with many small-shop CSV exports.

The app can detect a Walmart weekly sales CSV with columns such as `Store`, `Date`, `Dept`, and `Weekly_Sales`.
When this file is uploaded, the sidebar shows sample import controls where you can choose a store, year, and number of departments.

Because the Walmart file contains weekly sales value rather than true unit counts or current stock, the prototype estimates units and stock counts for demonstration. Use `Weekly` display period for this dataset.

For quicker testing, this project also includes `walmart_stockwise_demo.csv`, a smaller converted sample using Store 1, 2011, and the top 12 departments.

## NLG Coverage

The prototype demonstrates several NLG bases relevant to the assessment:

- Data interpretation: sales history is cleaned, aggregated, and converted into forecast features.
- Content selection: the report focuses on high-priority reorder items, overstock risk, trends, projected revenue, and data stability.
- Document planning: the output is structured into stock-up summary, next actions, money view, data stability, and data note.
- Microplanning: stock statuses are translated into phrases such as "Urgent stock-up", "Order soon", and "Possible overstock".
- Realisation: the app generates a readable report for non-technical users.
- Optional LLM enhancement: Gemini can rewrite the deterministic report while being constrained to the computed figures.

## Assessment Files

- `app.py`: Streamlit prototype
- `stockwise/`: reusable data import, validation, forecasting, inventory, Gemini, and NLG modules
- `tests/test_stockwise_core.py`: smoke/regression checks
- `sample_sales.csv`: one-year daily time-series sample data
- `docs/commercial_analysis.md`: draft commercial analysis
