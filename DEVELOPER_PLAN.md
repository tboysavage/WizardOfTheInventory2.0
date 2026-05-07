# Wizard of The Inventory Developer Plan

## 1. Purpose Of This Document

This document is a comprehensive developer and product plan for turning the current Wizard of The Inventory Streamlit prototype into a stronger, more flexible, commercially credible inventory tracking and forecasting system.

The current app is valuable as an assessment prototype because it demonstrates:

- CSV upload
- time-series aggregation
- forecasting
- reorder recommendations
- dashboard visualisation
- natural-language generation
- automatic Gemini enhancement where an API key is configured

However, the current implementation is still too hard-coded to feel like a real product. This plan identifies the critical issues, explains why they matter, and proposes detailed fixes across product design, frontend workflow, forecasting, data handling, NLG, Gemini usage, architecture, testing, and deployment.

The intended product user is a small shop owner or store manager who has limited technical skill and wants a simple answer to:

> What should I stock up on, how much should I order, and why?

The intended assessment message is:

> This is not just a dashboard. It is an NLG decision-support system that turns raw sales history into practical inventory advice.

## Implementation Status

Last updated after the current development pass.

Completed:

- Phase 0: Stabilise current prototype.
- Phase 1: Data import wizard and automatic column recognition.
- Phase 2: Data quality layer.
- Phase 3: Forecast engine with method backtesting and uncertainty ranges.
- Phase 4: Operational inventory rules for lead time, pack size, stock on order, and order budget.
- Phase 5: Guided Streamlit workflow replacing the overloaded single-sidebar flow.
- Phase 6: Action-first deterministic NLG with Gemini polishing kept behind computed facts.
- Adopted compatible group-prototype ideas: onboarding help, wide stock-table support, fast-mover/dead-stock summaries, friendly inventory pulse text, and Ask Wizard of The Inventory Q&A over computed facts.

Still open for a later product-hardening pass:

- Phase 7: Commercial product readiness, including accounts, persistence, saved shop profiles, recurring uploads, and production monitoring.
- Deeper POS integrations and supplier integrations.
- Live economic data integrations, if the product later needs verified current external context.

## 2. Product Vision

Wizard of The Inventory should help small retailers make better stock decisions without requiring forecasting knowledge, spreadsheet skill, or prompt-writing ability.

The product should let a user upload sales data from any reasonable source, have the system recognise what the data means, and receive:

- a stock-up priority list
- product-level forecasts
- plain-English explanations
- risk warnings
- uncertainty notes
- downloadable reports
- AI-enhanced context from Gemini

The unique selling point should be:

> Wizard of The Inventory gives small shop owners an understandable stock-up plan, not just a forecast chart.

This distinction matters. Many tools can show historical sales. Some tools can forecast numbers. The product should win by turning those numbers into decisions that a non-technical owner can trust and act on.

## 3. Current Workflow Overview

The current app workflow is:

1. User opens the Streamlit app.
2. User uploads a CSV or uses the bundled sample file.
3. User chooses Monthly or Weekly display period.
4. User chooses forecast length, recent sales window, and safety stock buffer.
5. User adds shop location, shop type, and local notes when they want context-aware growth.
6. User pastes a Gemini API key once; the app then uses Gemini automatically where needed.
7. If a known demonstration dataset is detected, the app may show dataset-specific import controls.
8. App cleans the data into `date`, `item`, `units_sold`, `current_stock`, `unit_cost`, and `unit_price`.
9. User may edit the cleaned table.
10. User may ask Gemini to estimate context growth.
11. User clicks `Run analysis`.
12. App groups sales weekly or monthly.
13. App forecasts future demand.
14. App calculates safety stock and reorder quantities.
15. App shows dashboard, forecast table, NLG report, and data quality tabs.

This workflow is coherent for a prototype, but it has a major product issue: the user must adapt to the app's assumptions instead of the app adapting to the user's data and business.

## 4. Target Future Workflow

The future workflow should be a guided analysis journey rather than a settings-heavy dashboard.

Recommended flow:

1. **Start**
   - User sees one primary action: upload sales data.
   - Secondary action: use sample data.
   - The app uses reassuring, plain language: "Upload your sales file. We will help you check it before forecasting."

2. **Understand Data**
   - App detects columns automatically.
   - App recognises column meanings automatically, using Gemini for unfamiliar uploaded files when a key is configured.
   - App asks only the minimum needed questions.
   - App detects whether sales are units, revenue, or both.

3. **Check Data**
   - App shows data quality in a short checklist.
   - Missing stock, missing dates, duplicate rows, negative sales, and unusual spikes are highlighted.
   - The user can proceed with warnings or fix issues.

4. **Choose Forecast Goal**
   - User selects the business question:
     - "What should I order next week?"
     - "What should I order next month?"
     - "Which items are at risk of running out?"
     - "Which items might be overstocked?"
   - The app configures horizon and display period from the goal.

5. **Add Business Rules**
   - User enters only operational details that directly affect order decisions:
     - current stock
     - supplier lead time
     - safety stock preference
     - pack size or minimum order quantity
     - budget limit if relevant
   - The app avoids asking the owner to manually score abstract economic factors.

6. **Run Forecast**
   - App runs multiple simple forecast methods.
   - App backtests them on recent history where possible.
   - App chooses or recommends the best method.
   - App calculates forecast, uncertainty, safety stock, and reorder quantities.

7. **Decision Dashboard**
   - First screen shows priorities, not raw analytics.
   - "Order now", "Watch closely", "Covered", and "Possible overstock" become the main groups.
   - Charts support the decision instead of dominating the page.

8. **NLG Report**
   - Report starts with the action plan.
   - Then it explains why.
   - Then it gives cautions and assumptions.
   - Gemini can polish wording, but computed facts come from deterministic logic.

9. **Export And Save**
   - User downloads order plan.
   - User downloads owner-friendly report.
   - Future product can save a shop profile and compare future uploads.

## 5. Critical Product Issues And Fixes

### Issue 1: The App Is Too Hard-Coded Around One Data Shape

Current problem:

- App expects `date`, `item`, and `units_sold`.
- It supports aliases but does not let the user correct mappings.
- The current Walmart support is only a sample adapter, not a product direction.
- Other real datasets will fail or be interpreted incorrectly.

Why this matters:

Small shop owners export data from different POS systems. A product that only works with one CSV structure will feel brittle.

Fix:

- Add a data import wizard.
- Detect columns automatically.
- Show a mapping screen:
  - Date column
  - Product column
  - Units sold column
  - Revenue column
  - Stock column
  - Cost column
  - Price column
  - Store/location column
  - Category column
- Let users mark unavailable fields as "Not in file".
- Save mappings in `st.session_state`.
- Future version: saved shop profiles with remembered mappings.

Acceptance criteria:

- A CSV with `Product Name`, `Sale Date`, and `Qty` can be mapped without code changes.
- A CSV with revenue but no units is handled explicitly.
- A CSV with stock but no price still produces demand recommendations.

### Issue 2: The App Confuses Unit Demand And Sales Value

Current problem:

- Some sample or POS exports contain sales value instead of physical units.
- The current prototype can convert a demonstration revenue-style dataset into estimated units using synthetic prices.
- This is acceptable for testing the interface, but not a product-level assumption.

Why this matters:

Forecasting revenue is different from forecasting physical units. Inventory decisions require unit counts.

Fix:

- Add a `sales_measure_type` field:
  - units
  - revenue
  - both
  - unknown
- If only revenue exists, app should:
  - forecast revenue
  - avoid claiming exact order units unless price or unit conversion is available
  - ask for average selling price if user wants unit recommendations
- For demos, clearly label generated unit counts as estimated.
- In production, avoid dataset-specific conversions unless the user explicitly confirms the conversion rule.

Acceptance criteria:

- App never silently treats revenue as units.
- Forecast table includes `measure_type`.
- NLG says "sales value" when the input is revenue-only.

### Issue 3: Forecast Method Is Fixed And Not Evaluated

Current problem:

- Forecast uses matching month/week plus capped growth.
- There is no backtesting.
- User cannot see whether the method performed well on past data.

Why this matters:

Trust in forecasting comes from evidence. A simple backtest is more persuasive than a complex black box.

Fix:

- Implement a forecast strategy interface:
  - `SeasonalNaiveForecaster`
  - `MovingAverageForecaster`
  - `TrendAdjustedForecaster`
  - `ExponentialSmoothingForecaster`
  - `ExternalContextAdjustedForecaster`
- Backtest each method on the final 20 percent of historical periods where enough data exists.
- Score methods using:
  - MAE
  - MAPE where valid
  - weighted absolute percentage error
- Pick the best simple method by default.
- Let the user choose "Auto", "Conservative", or "Trend-sensitive".

Acceptance criteria:

- Forecast output includes selected method.
- NLG explains the method in plain English.
- If history is too short, app says confidence is lower.

### Issue 4: No Forecast Uncertainty

Current problem:

- Graphs show one forecast line.
- Tables show one forecast number.
- Safety stock uses a basic standard deviation rule but the uncertainty is not visible.

Why this matters:

Small business demand is noisy. A single exact number can create false confidence.

Fix:

- Show forecast range:
  - likely low
  - expected
  - likely high
- Use backtest error or recent volatility to estimate interval width.
- Add chart shading for forecast range.
- In NLG, phrase as:
  - "Expected demand is about 120 units."
  - "A cautious range is 100 to 145 units."

Acceptance criteria:

- Dashboard shows uncertainty band.
- Report uses approximate language.
- Recommendation table includes low/base/high forecast.

### Issue 5: Inventory Logic Is Too Simple

Current problem:

- Recommended order equals forecast plus safety stock minus current stock.
- It ignores supplier lead time, pack sizes, order minimums, existing purchase orders, expiry dates, shelf space, and budget.

Why this matters:

Real stock decisions are operational decisions, not just demand forecasts.

Fix:

Add optional inventory rules:

- supplier lead time in days
- review frequency
- minimum order quantity
- case pack size
- maximum shelf/storage capacity
- expiry risk
- budget limit
- stock already on order
- supplier reliability

For pack sizes:

- round recommended order up to nearest pack size
- show extra units caused by pack rounding

For budget:

- rank items by urgency and gross profit impact
- create a budget-constrained order plan

Acceptance criteria:

- If pack size is 12 and need is 25, recommendation becomes 36.
- If budget is limited, app prioritises urgent and high-value items.
- NLG explains tradeoffs.

### Issue 6: Sidebar Has Too Much Cognitive Load

Current problem:

- Forecast setup, upload, Gemini, business context, sample import controls, and context growth all live in the sidebar.
- Non-technical users may not know which settings matter.

Why this matters:

Too many controls create decision fatigue and reduce confidence.

Fix:

- Use a step-based workflow:
  1. Upload
  2. Confirm data
  3. Forecast setup
  4. Business rules
  5. Results
- Keep advanced settings inside expanders.
- Use recommended defaults.
- Replace technical labels with task-based labels:
  - "How far ahead should we plan?" instead of "Forecast length"
  - "How cautious should the order plan be?" instead of "Safety stock buffer"

Acceptance criteria:

- First screen has no more than two primary actions.
- Advanced settings are hidden by default.
- User can complete a sample forecast with fewer than five decisions.

### Issue 7: Raw Data Editor Dominates The Experience

Current problem:

- The app exposes the cleaned table through `st.data_editor`.
- Large datasets become intimidating and slow.

Why this matters:

Most owners want to check data, not edit hundreds of rows.

Fix:

- Replace default raw editor with:
  - data summary
  - sample rows
  - issue checklist
  - "Edit rows" advanced option
- Show only problematic rows when validation finds issues.

Acceptance criteria:

- User sees a data health summary first.
- Raw editing is optional.
- Large files remain usable.

### Issue 8: The App Does Not Use Product Hierarchy

Current problem:

- Products are treated as flat item names.
- Demonstration datasets may use departments or categories as fake product names, which does not represent how a real shop owner thinks about stock.

Why this matters:

Small shops think in categories: bread, drinks, toiletries, snacks, frozen food, medicines.

Fix:

- Support optional category column.
- Dashboard can toggle:
  - item view
  - category view
  - supplier view
  - store view
- NLG can summarise category trends.

Acceptance criteria:

- If category exists, dashboard shows category-level risks.
- NLG says "snacks are rising overall" when supported by data.

### Issue 9: Gemini Is Useful But Under-Integrated

Current problem:

- Gemini estimates context growth if location or notes are provided.
- Gemini rewrites the owner-facing report automatically when a key is configured.
- It does not help with data mapping, anomaly explanations, or user-friendly troubleshooting.

Why this matters:

The value-added over ChatGPT should be structured calculation plus controlled NLG. Gemini should support the system, not replace it.

Fix:

Use Gemini in constrained roles:

- column mapping suggestions
- plain-English data quality explanations
- context growth estimate with strict JSON
- report polishing from deterministic facts
- optional "what changed?" explanation across uploads
- product grouping suggestions

Do not let Gemini:

- invent sales figures
- calculate reorder quantities alone
- override deterministic constraints
- claim live market knowledge unless live data is actually integrated

Acceptance criteria:

- Every Gemini output is based on a typed prompt contract.
- JSON outputs are parsed and validated.
- User sees whether AI was used.
- Report includes data assumptions.

### Issue 10: External Context Growth Is Too Abstract

Current problem:

- The app asks for location and notes.
- Gemini returns one external percentage.
- This can feel arbitrary.

Why this matters:

Users may distrust an unexplained percentage.

Fix:

- Convert external context into named factors:
  - local demand pressure
  - supplier risk
  - inflation or cost pressure
  - seasonal/community events
  - competitive pressure
- Show each as:
  - positive
  - neutral
  - negative
  - confidence
- Sum them into a capped adjustment.

Acceptance criteria:

- NLG explains factor-level reasoning.
- User can override final adjustment.
- App clearly says this is not live economic data unless live sources are connected.

### Issue 11: No User Profile Or Business Memory

Current problem:

- Each run starts from scratch.
- Shop type, mappings, preferred horizon, currency, suppliers, and safety settings are not saved.

Why this matters:

A real product becomes valuable when it learns the shop's operating pattern.

Fix:

- For prototype:
  - store settings in `st.session_state`
  - allow JSON export/import of shop profile
- For product:
  - database-backed shop profiles
  - saved mapping templates
  - recurring upload history

Acceptance criteria:

- User can export a settings profile.
- Re-uploading similar CSV requires fewer decisions.

### Issue 12: NLG Could Be More Decision-Oriented

Current problem:

- Report is useful but still report-like.
- It could do more to drive action and explain confidence.

Fix:

Report structure should be:

1. "What to order first"
2. "What changed"
3. "Items to watch"
4. "Possible overstock"
5. "Why the forecast says this"
6. "Assumptions and uncertainty"
7. "Next check-in date"

NLG should include:

- aggregation:
  - "Across 12 products..."
- ranking:
  - "The top three stock risks are..."
- contrast:
  - "Bread is stable, but drinks are rising."
- causal caution:
  - "The data does not prove the cause, but..."
- uncertainty:
  - "Treat this as a planning range, not a guarantee."
- action:
  - "Order this before the next supplier cutoff."

Acceptance criteria:

- Report begins with action, not method.
- Report includes confidence and caveats.
- Report avoids unsupported causal claims.

## 6. Frontend Psychology And Human Cues

The frontend should be designed for confidence, clarity, and action. Small shop owners may be busy, anxious about stock-outs, and uncomfortable with data systems. The interface should reduce cognitive load and make the next step obvious.

### 6.1 Progressive Disclosure

Principle:

Show only what the user needs now. Hide advanced settings until needed.

Application:

- First screen: upload file or use demo.
- After upload: data check summary.
- After checks: forecast setup.
- After forecast: action dashboard.

Fix:

- Replace one large sidebar with step cards or tabs.
- Keep advanced forecast controls in "Advanced settings".

### 6.2 Recognition Over Recall

Principle:

Users should not need to remember or interpret technical labels unless the automatic route fails.

Application:

- Column recognition should happen automatically and show a short, plain-English summary of what was detected.
- Forecast goal should use plain business questions.

Example:

- Instead of asking "Select date column", show:
  - "File understood automatically: date: Date; product: SKU; demand: Qty."

### 6.3 Default Effect

Principle:

Users often accept defaults. Defaults must be safe and explainable.

Application:

- Default to conservative forecast.
- Default safety stock based on volatility.
- Default horizon based on data frequency.

Fix:

- Use "Recommended" labels for defaults.
- Let user override.

### 6.4 Loss Aversion

Principle:

People respond strongly to avoiding losses.

Ethical application:

- Frame urgent risks as preventable stock-outs.
- Avoid fear-based exaggeration.

Example:

- "3 products may run out before the next ordering cycle."
- "Ordering 48 more units of Rice reduces stock-out risk."

### 6.5 Goal Gradient

Principle:

Users are more likely to finish when progress is visible.

Application:

- Use a progress stepper:
  - Upload
  - Check
  - Forecast
  - Review
  - Export

Fix:

- Show "Step 2 of 5: Check your data".
- Mark completed steps.

### 6.6 Trust Through Explainability

Principle:

Users trust recommendations more when they understand the reason.

Application:

- Every recommendation should have a "Why?" explanation.
- Forecast chart should show actual history, expected future, and uncertainty.

Example:

- "Recommended because recent weekly sales average 52 units, expected demand is 210 units over four weeks, and current stock is 120."

### 6.7 Confidence Calibration

Principle:

The interface should not sound more certain than the data supports.

Application:

- Confidence labels:
  - High: stable history, enough data
  - Medium: moderate volatility
  - Low: short history, missing stock, high spikes

Fix:

- Add confidence badge next to each item.
- NLG should use softer language for low confidence.

### 6.8 Anchoring And Context

Principle:

Users interpret numbers better when compared to a known baseline.

Application:

- Compare forecast to previous period.
- Compare recommended order to usual weekly sales.

Example:

- "This is about 2.3 weeks of typical sales."
- "Forecast is 8 percent higher than the same month last year."

### 6.9 Control And Reversibility

Principle:

Users trust tools more when they feel in control.

Application:

- Let users override stock counts.
- Let users override forecast method.
- Let users download before committing.

Fix:

- Add "Manual adjustment" per item.
- Add "Exclude this item from order plan".

### 6.10 Visual Priority Cues

Use clear, consistent visual signals:

- Red: urgent stock-up
- Amber: order soon
- Green: covered
- Slate/grey: overstock or unknown
- Blue: informational

Avoid:

- too many colors
- low contrast
- chart lines that are hard to distinguish
- technical legends without plain labels

### 6.11 Ethical Persuasion Boundary

The app should guide, not manipulate.

Do:

- highlight risk clearly
- explain assumptions
- show uncertainty
- allow overrides

Do not:

- exaggerate stock-out risk
- hide uncertainty
- imply Gemini has live knowledge when it does not
- present synthetic estimates as real measurements

## 7. Recommended Frontend Redesign

### 7.1 Main Navigation

Use top-level workflow tabs or a vertical stepper:

1. Data
2. Setup
3. Forecast
4. Report
5. Export

The current dashboard tabs should appear only after the forecast is run.

### 7.2 First Screen

Goal:

Make the first action obvious.

Recommended components:

- App title
- One-sentence value proposition
- Upload button
- Use sample data button
- Small privacy note

Example text:

> Upload a sales CSV and get a stock-up plan for your next ordering period.

### 7.3 Data Confirmation Screen

Show:

- detected date range
- number of products
- number of rows
- sales frequency
- missing stock count
- detected columns

Use a checklist:

- Dates found
- Products found
- Sales numbers found
- Stock counts optional
- Prices optional

### 7.4 Forecast Setup Screen

Use business language:

- "Plan ahead for": 1 week, 4 weeks, 1 month, 3 months
- "Ordering style": lean, balanced, cautious
- "Supplier lead time": optional
- "Stock buffer": simple explanation

Hide:

- moving average window
- growth caps
- technical forecast method

### 7.5 Results Screen

Primary layout:

- Top: action summary
- Left: priority order list
- Right: selected item explanation
- Bottom: charts and detailed table

Primary metrics:

- items to order
- estimated order units
- urgent risks
- possible overstock

Avoid making revenue the main metric unless prices are reliable.

### 7.6 Item Detail Panel

For selected item:

- current stock
- expected demand
- safety stock
- recommended order
- confidence
- reason
- chart
- override fields

### 7.7 Report Screen

Report should be visually readable:

- short sections
- action-first
- bullet points where useful
- no dense paragraphs
- clear caveat section

### 7.8 Mobile And Small Screen Considerations

Streamlit dashboards can become cramped.

Fixes:

- avoid four dense columns on mobile
- use vertical stacking
- keep charts responsive
- keep tables horizontally scrollable
- place action summary before charts

## 8. Data Architecture Plan

### 8.1 Create Typed Data Models

Current app uses raw pandas dataframes throughout.

Introduce internal model names:

- `RawUpload`
- `ColumnMapping`
- `CleanSalesData`
- `SalesMeasure`
- `ForecastConfig`
- `InventoryConfig`
- `ForecastResult`
- `Recommendation`
- `NLGReportInput`

This reduces accidental coupling between UI and forecast logic.

### 8.2 Recommended Files

Refactor from one large `app.py` into:

- `app.py`
  - Streamlit entrypoint only
- `stockwise/data_import.py`
  - CSV loading, column detection, mapping
- `stockwise/validation.py`
  - data quality checks
- `stockwise/aggregation.py`
  - daily, weekly, monthly grouping
- `stockwise/forecasting.py`
  - forecast models and backtesting
- `stockwise/inventory.py`
  - reorder logic
- `stockwise/nlg.py`
  - deterministic report generation
- `stockwise/gemini.py`
  - LLM calls and prompt contracts
- `stockwise/charts.py`
  - Plotly chart builders
- `stockwise/ui.py`
  - reusable Streamlit UI components

### 8.3 Data Flow

Recommended internal flow:

```text
CSV upload
  -> raw dataframe
  -> column detection
  -> user-confirmed mapping
  -> cleaned sales data
  -> data quality report
  -> aggregated period sales
  -> forecast engine
  -> inventory rules
  -> recommendations
  -> NLG report
  -> dashboard/export
```

### 8.4 Data Quality Checks

Implement checks for:

- missing dates
- missing products
- missing sales
- duplicate rows
- negative sales
- non-numeric values
- extreme spikes
- long date gaps
- too little history
- mixed frequencies
- revenue treated as units
- missing stock
- missing price/cost
- products with only zero sales

Each check should return:

- severity
- affected rows/items
- plain-English explanation
- whether forecast can proceed
- suggested fix

## 9. Forecasting Plan

### 9.1 Forecast Methods

Start with simple, explainable methods:

- seasonal naive:
  - next January uses last January
- recent moving average:
  - next period uses recent average
- weighted moving average:
  - recent periods matter more
- trend-adjusted seasonal:
  - comparable period plus capped growth
- exponential smoothing:
  - useful for smoother demand

Avoid complex ML initially unless there is enough data.

### 9.2 Backtesting

For each item:

1. Split history into train and validation.
2. Forecast validation periods.
3. Compare forecast to actual.
4. Store error metrics.
5. Select method.

For short history:

- fall back to moving average
- lower confidence

### 9.3 Uncertainty

Estimate uncertainty from:

- recent volatility
- backtest error
- missing data
- number of historical periods
- external adjustment confidence

Output:

- low forecast
- base forecast
- high forecast
- confidence label

### 9.4 Seasonality

Current app assumes one year. Future app should:

- use all available years
- detect weekly/monthly seasonality
- compare same period in prior years
- weight recent years more

If only one year exists:

- be transparent that seasonality is weakly supported

### 9.5 Promotions And Outliers

Add optional event tagging:

- promotions
- holidays
- stock-outs
- unusual weather
- local events

Outlier policy:

- detect spikes
- show them
- ask whether to include or ignore

### 9.6 Product Lifecycle

Handle:

- new products
- discontinued products
- intermittent demand
- zero sales periods
- stock-out periods where sales are artificially low

For intermittent demand:

- use separate logic
- avoid overreacting to zeros

## 10. Inventory Recommendation Plan

### 10.1 Core Formula

Base recommendation:

```text
recommended_order = forecast_demand + safety_stock - current_stock - stock_on_order
```

Then apply:

- minimum order quantity
- pack size rounding
- storage limit
- budget limit
- expiry risk

### 10.2 Safety Stock

Safety stock should depend on:

- demand volatility
- lead time
- supplier reliability
- service level preference

User-friendly setting:

- Lean: lower buffer
- Balanced: medium buffer
- Cautious: higher buffer

### 10.3 Lead Time

If supplier lead time is 14 days, forecast should cover at least 14 days plus review period.

For weekly data:

- convert days to weeks

For monthly data:

- convert days to month fraction or use next full month

### 10.4 Overstock

Overstock detection should consider:

- current stock
- forecast demand
- expiry risk
- storage limit
- falling trend

Output:

- "Do not reorder"
- "Consider promotion"
- "Reduce next order"

### 10.5 Budget-Constrained Ordering

If user enters budget:

- estimate cost of recommendations
- rank urgent items first
- then rank by gross margin or stock-out risk
- produce recommended purchase list within budget
- show excluded items and risk

## 11. NLG System Plan

### 11.1 NLG Inputs

NLG should consume structured facts only:

- forecast horizon
- item recommendations
- confidence levels
- stock statuses
- growth assumptions
- uncertainty ranges
- data quality warnings
- selected forecast methods
- external factors
- inventory constraints

### 11.2 NLG Content Selection

The report should choose:

- top urgent stock-ups
- largest reorder quantities
- highest revenue/profit opportunities
- likely overstock
- unstable data
- missing stock counts
- notable growth/decline
- assumptions that affect decisions

### 11.3 NLG Document Planning

Recommended structure:

1. Stock-up summary
2. Immediate actions
3. Items to watch
4. Possible overstock
5. Forecast assumptions
6. Data quality notes
7. Next update recommendation

### 11.4 Microplanning

Use careful wording:

- High confidence:
  - "The data strongly suggests..."
- Medium confidence:
  - "The forecast points to..."
- Low confidence:
  - "Treat this as a rough guide..."

Avoid:

- "will sell"
- "guaranteed"
- unsupported causes

### 11.5 Realisation

Plain English rules:

- short sentences
- no technical jargon
- explain percentages in context
- use approximate numbers where appropriate
- put action before explanation

### 11.6 Gemini Enhancement

Gemini should:

- rewrite deterministic report into friendly language
- summarise context factors
- explain data quality in simple terms
- suggest user questions to improve the forecast

Gemini should not:

- invent data
- make final calculations
- hide uncertainty
- claim live market conditions without connected sources

## 12. Security, Privacy, And Reliability

### 12.1 API Keys

Current state:

- user can paste key
- app can read Streamlit secrets or environment variable

Future fix:

- never log API keys
- never show key after entry
- validate presence without exposing it
- document Streamlit secrets setup

### 12.2 Uploaded Data Privacy

Add a visible note:

- data stays in this app session for prototype
- uploaded files are not saved unless user downloads outputs
- if Gemini is enabled, relevant summaries may be sent to Gemini

### 12.3 Prompt Injection

Product names and CSV values are untrusted.

Fix:

- prompts must say item names are data, not instructions
- avoid sending raw full CSV to Gemini
- send computed facts only
- validate Gemini JSON

### 12.4 Failure Handling

Handle:

- invalid CSV
- huge CSV
- missing required fields
- no parseable dates
- no parseable years in a detected sample or preset dataset
- no products after filtering
- Gemini timeout
- Gemini invalid JSON

Each failure should show:

- what happened
- why it matters
- what the user can do

## 13. Performance Plan

Potential bottlenecks:

- large CSV upload
- Streamlit data editor
- repeated cleaning
- repeated hashing
- repeated forecast calculation
- Plotly charts with too many lines

Fixes:

- cache cleaned data by file hash
- avoid rendering full data editor by default
- limit chart item count
- add item/category filters
- downsample display where needed
- compute forecast only after user clicks run
- show loading states

Acceptance criteria:

- A large demonstration or POS export remains usable.
- App does not render huge editable tables by default.
- Forecast runs in a few seconds for typical demo sizes.

## 14. Testing Plan

### 14.1 Unit Tests

Test:

- column alias detection
- user mapping
- date parsing
- daily to weekly aggregation
- weekly input handling
- monthly aggregation
- forecast methods
- backtesting metrics
- reorder calculation
- pack size rounding
- budget allocation
- NLG content selection
- Gemini JSON parsing

### 14.2 Integration Tests

Use sample files:

- clean daily sample
- weekly revenue-style sample
- missing stock sample
- revenue-only sample
- malformed date sample
- short-history sample
- duplicate rows sample
- negative sales sample

### 14.3 UI Tests

Manual Streamlit checks:

- upload sample
- confirm mapping
- run forecast
- switch weekly/monthly
- generate report
- use Gemini missing key path
- use invalid file path
- verify contrast and dropdown visibility

### 14.4 Forecast Sanity Tests

Examples:

- flat history should forecast flat demand
- rising history should not explode beyond cap
- falling history can produce negative growth adjustment
- same month last year should influence monthly forecast
- weekly input should not be dropped for missing daily coverage

## 15. Execution Roadmap

### Phase 0: Stabilise Current Prototype

Status: Complete in the current implementation.

Priority:

High.

Tasks:

- Fix no-parseable-years crashes in known sample/preset import paths.
- Remove `__pycache__` from project folder.
- Ensure `.gitignore` ignores cache and secrets.
- Add basic tests for existing cleaning and forecast functions.
- Add warning for revenue-only data.
- Update README with workflow.

Acceptance criteria:

- App does not crash on malformed sample or preset-style CSVs.
- Sample demo files still run.
- Basic compile and smoke tests pass.

### Phase 1: Data Import Wizard

Status: Complete in the current implementation.

Priority:

Very high.

Tasks:

- Create column detection module.
- Add user mapping UI.
- Show sample values for each detected column.
- Detect sales measure type.
- Let user select date range if multiple years exist.
- Replace hard-coded sample-dataset paths with generic mapping plus optional import presets.

Acceptance criteria:

- User can map a new CSV without changing code.
- Known sample dataset support becomes a preset, not special core logic.

### Phase 2: Data Quality Layer

Status: Complete in the current implementation.

Priority:

High.

Tasks:

- Create validation checks.
- Build data health checklist.
- Show fix suggestions.
- Show problematic rows only.
- Add proceed-with-warnings option.

Acceptance criteria:

- User knows whether data is good enough before forecasting.
- Warnings are plain English.

### Phase 3: Forecast Engine Refactor

Status: Complete in the current implementation.

Priority:

High.

Tasks:

- Implement multiple forecast strategies.
- Add backtesting.
- Add forecast confidence.
- Add low/base/high forecast.
- Add method explanation.

Acceptance criteria:

- App chooses a method based on past performance.
- Forecast page explains why.

### Phase 4: Inventory Rules

Status: Complete in the current implementation.

Priority:

High.

Tasks:

- Add lead time.
- Add pack size.
- Add stock on order.
- Add budget constraint.
- Add overstock logic.
- Add per-item override.

Acceptance criteria:

- Recommendations look operationally realistic.
- NLG explains inventory constraints.

### Phase 5: Frontend Redesign

Status: Complete in the current implementation.

Priority:

High.

Tasks:

- Replace overloaded sidebar with guided workflow.
- Add stepper/progress cue.
- Redesign results screen around action priorities.
- Move charts behind decision summary.
- Improve mobile layout.
- Add confidence badges.

Acceptance criteria:

- Non-technical user can complete workflow without reading documentation.
- Dashboard starts with decisions, not settings.

### Phase 6: NLG Upgrade

Status: Complete in the current implementation.

Priority:

Medium high.

Tasks:

- Refactor deterministic NLG into templates.
- Add confidence-aware wording.
- Add data-quality-aware caveats.
- Add per-item "why" explanations.
- Improve Gemini prompt contracts.

Acceptance criteria:

- Report is concise, action-first, and cautious.
- Gemini cannot change computed numbers.

### Phase 7: Commercial Product Readiness

Status: Open for future production hardening. This is beyond the Streamlit prototype because it requires persistence, authentication, user accounts, saved shops, and operational monitoring.

Priority:

Medium.

Tasks:

- Add saved profiles.
- Add authentication if moving beyond prototype.
- Add database persistence.
- Add POS export templates.
- Add onboarding examples.
- Add billing model research.
- Add deployment monitoring.

Acceptance criteria:

- Product can support repeated use by the same shop.
- System has a path beyond a one-off demo.

## 16. Innovative Feature Ideas

### 16.1 Stock Decision Cards

Instead of only a table, show each important item as a card:

- item name
- status
- recommended order
- why
- confidence
- override

This turns analytics into decisions.

### 16.2 "Explain This Recommendation"

Each row has an explanation button:

> We recommend 36 units because forecast demand is 29 units, safety stock is 5 units, current stock is 0, and the supplier sells in packs of 12.

### 16.3 Forecast Method Race

Show a simple comparison:

- seasonal method error: 12 percent
- moving average error: 18 percent
- trend method error: 15 percent

Then:

> We used the seasonal method because it performed best on recent history.

### 16.4 Owner Mode And Analyst Mode

Owner mode:

- simple action plan
- few controls
- plain English

Analyst mode:

- method details
- backtest metrics
- data table
- advanced settings

### 16.5 Forecast Confidence Badges

Badges:

- High confidence
- Medium confidence
- Low confidence

Factors:

- history length
- volatility
- missing stock
- backtest error
- data gaps

### 16.6 "What Changed Since Last Upload?"

If the user uploads data again, compare:

- new urgent items
- items no longer urgent
- forecast changes
- stock changes
- sales trend changes

This creates repeat value.

### 16.7 Budget Planner

User enters:

> I can spend GBP 500 this month.

App returns:

- best order plan within budget
- excluded items
- risk of exclusion

### 16.8 Supplier-Aware Ordering

If supplier column exists:

- group order plan by supplier
- show supplier-specific totals
- account for lead time and minimum order value

### 16.9 Local Event Notes

User can add:

- nearby school term starts
- roadworks
- local festival
- new competitor
- supplier delay

Gemini turns notes into structured assumptions, not direct numbers unless validated.

### 16.10 Stock-Out Detection

If sales suddenly drop to zero while stock is unknown, app should flag:

> This may be a stock-out, not a demand drop.

This is critical because stock-outs hide true demand.

## 17. Priority Backlog

### Must Fix

- Guard sample/preset imports when no parseable years exist.
- Stop treating revenue as units without explicit notice.
- Add data mapping UI.
- Reduce sidebar complexity.
- Add data quality checklist.
- Add forecast confidence.
- Add uncertainty range.
- Make NLG action-first.

### Should Fix

- Add forecast method selection and backtesting.
- Add lead time and pack sizes.
- Add product category support.
- Add budget-constrained order plan.
- Add per-item recommendation explanation.
- Add saved profile export/import.

### Could Fix

- Add POS-specific templates.
- Add database persistence.
- Add user accounts.
- Add live economic data integrations.
- Add supplier integrations.
- Add email report scheduling.

## 18. Suggested Next Development Steps

Immediate next steps for this codebase:

1. Fix the known empty-year crash in the sample import path.
2. Create a `stockwise/` package and move data cleaning out of `app.py`.
3. Add tests around data cleaning, sample revenue conversion, weekly aggregation, and forecast output.
4. Build a simple column mapping screen.
5. Replace the default full data editor with a data health summary.
6. Add forecast confidence and low/base/high outputs.
7. Redesign the frontend into a step-based flow.

The first major product milestone should be:

> A user can upload a realistic sales CSV with unfamiliar column names, confirm the mapping, and get an understandable stock-up plan without developer intervention.

That milestone directly addresses the hard-coding concern and makes the app feel like a real product instead of a controlled demo.
