# Commercial Analysis: Wizard of The Inventory

## 1. Vision

Wizard of The Inventory is a lightweight inventory tracking and forecasting system for small shop owners. The product turns ordinary sales history into practical stock-up advice: what to order, how much to order, which products are trending up or down, and where the owner may be holding too much stock. Its core value is not just that it creates a forecast, but that it explains the forecast in plain English for a non-technical user.

The proposed users are small independent retailers: convenience shops, mini-markets, local grocers, small household goods shops, kiosks, campus shops, independent pharmacies, and specialist stores. These businesses often know their customers well but may not have dedicated analysts, advanced point-of-sale integrations, or time to interpret spreadsheets. Their inventory decisions are commercially important because stock-outs lose sales and customer trust, while overstock ties up cash, consumes shelf space, and may create waste or discounting pressure.

The product workflow is deliberately simple. The owner uploads a one-year CSV exported from a till, spreadsheet, or POS system. In the prototype's recommended format, the file is a time series with `date`, `item`, and `units_sold`, covering January 1 to December 31. If current stock, cost price, and selling price are available, the system also estimates reorder quantities and projected revenue or gross profit. The application then shows four outputs:

1. A dashboard of sales history, forecast demand, and stock-up priorities.
2. A reorder table ranking items by urgency.
3. An owner-friendly natural-language report.
4. A downloadable stock plan that can be used when contacting suppliers.

The natural-language generation (NLG) component is central to the system. A typical inventory dashboard might show graphs, but a small shop owner may still need to infer what action to take. Wizard of The Inventory performs the content selection and document planning step for them. It chooses the most important products, names the risks, explains data stability, and translates numeric results into operational recommendations such as "order 185 units of Bread Loaf first" or "Tea Bags 80s may be overstocked for the next three months." This is the value-added layer: the system is not simply a charting tool; it is a decision explanation tool.

The prototype demonstrates two NLG modes. The default mode is deterministic and auditable: the system calculates forecasts, applies safety stock, classifies product status, and generates a structured report from templates. This is important for trust because the report is grounded in numbers the user can inspect. The optional Gemini mode then rewrites the deterministic report into a more polished owner-facing style. This design keeps the LLM constrained. Gemini is used for language quality, tone, and clarity, not for inventing forecasts. The system therefore gets the benefit of a modern LLM while reducing hallucination risk.

The unique selling point is "forecasting that speaks shop-owner language." Large retail systems often focus on POS, payments, ecommerce, and complex inventory workflows. Chatbots such as Gemini or ChatGPT can explain a spreadsheet if the user writes a good prompt, but they do not automatically clean the data, run consistent forecasting logic, calculate reorder quantities, generate charts, or preserve a repeatable workflow. Wizard of The Inventory packages these steps into a single guided experience for the owner.

From an NLG perspective, the product is also a useful example because the generated text has a clear business purpose. The system does not generate open-ended prose; it generates decision support. The pipeline starts with signal detection: recent sales level, trend, current stock, safety stock, projected revenue, and data stability. It then performs content determination by choosing which items deserve attention. For example, the report does not list every historical sale; it selects urgent reorder items, rising demand items, and possible overstock. The document planning stage gives the owner a predictable structure: stock-up summary, next actions, money view, data stability, and data note. Microplanning turns product statuses into phrases that carry business meaning, such as "Order soon" or "Possible overstock." Surface realisation then produces complete sentences that are short, direct, and action-oriented.

This design matters commercially because trust is a major barrier for AI tools in small businesses. If a shop owner sees a generic LLM paragraph with no link to the underlying figures, they may not know whether to act on it. Wizard of The Inventory keeps the language grounded in a table that the owner can inspect and download. The optional Gemini step is therefore framed as report polishing, not hidden decision-making. In a production version, the app should show "why this was recommended" for each product: forecast demand, stock on hand, safety buffer, and final order quantity. That explanation layer is part of the product, not just a technical detail.

The first commercial version would focus on a narrow, practical job: monthly stock planning. The owner would update the sales CSV once a week or month, then review the forecast before placing supplier orders. The system would not try to replace a full POS platform at launch. It would instead be an affordable forecasting and explanation layer that can sit on top of whatever tool the shop already uses. That makes adoption easier because the owner does not need to migrate their payment system, product catalogue, or accounting records.

The prototype also includes a lightweight context layer for external conditions. Sales history is still the anchor, but the owner can provide a shop location, shop type, and optional local notes; Gemini can then estimate a cautious positive or negative growth adjustment using general background knowledge about factors such as economic conditions, competition, regulation, technology change, consumer trends, supply chain pressure, labour conditions, and local community context. This keeps the user input small while acknowledging that small shops are affected by events that are not visible in last year's sales table. The adjustment is capped, so it changes the forecast without overwhelming the underlying sales evidence.

## 2. Market

The initial market should be the UK independent retail and small business sector, with a possible first beachhead in Scotland because the project is based around a UK university context. The UK has a large base of small businesses. The Department for Business and Trade estimated that, at the start of 2025, there were 5.7 million UK private sector businesses, including 5.64 million small businesses with 0 to 49 employees and 38,435 medium-sized businesses.[^gov-bpe] SMEs represented 99.85% of the private sector business population.[^gov-bpe]

The most relevant sector is wholesale and retail trade. In the 2025 business population estimates, the UK had 547,000 SMEs in Wholesale and Retail Trade, around 10% of all SMEs.[^gov-industries] That figure is a broad sector, so not every business in it is a small shop with stock shelves. However, it gives a realistic upper boundary for the UK opportunity. If Wizard of The Inventory initially targeted only the smallest independent retailers and ignored large chains, ecommerce-only sellers, and businesses already committed to advanced inventory platforms, a conservative serviceable obtainable market might be 0.5% to 2% of that 547,000 figure over the first several years. That is roughly 2,700 to 10,900 UK customers.

The pain is commercially credible. Independent retail is under pressure from rent, energy, labour costs, business rates, theft, ecommerce competition, and consumer spending changes. Centre for Retail Research data reported by retail trade press showed 13,479 UK store closures and 169,395 retail job losses in 2024, with independent store closures making up a large share of the total.[^crr] The British Retail Consortium also reported a total retail crime cost of £4.2 billion in its 2025 survey, including £2.2 billion from customer theft.[^brc] Wizard of The Inventory does not solve every pressure facing small shops, but better stock decisions can improve cash discipline and reduce avoidable losses from stock-outs, waste, slow-moving inventory, and rushed supplier orders.

The willingness to pay should be modest because the target users are cost-sensitive. Existing POS systems show the relevant price range. Square for Retail has a UK Free tier and a Plus tier at £49 per month per location.[^square] Shopify UK lists Basic ecommerce from £19 per month when billed yearly and a retail/POS-oriented option at £69 per month.[^shopify] Lightspeed Retail UK pricing starts at £75 per month, rising to £149 and £189 for more advanced tiers, with integrated forecasting appearing as part of higher retail capability.[^lightspeed] This suggests that a dedicated small-shop forecasting add-on should be cheaper than a full POS replacement.

Recommended pricing:

- Free trial: upload sample-sized CSVs, limited to a few products and one report.
- Starter: £15 per month for one shop, CSV upload, charts, reorder table, and deterministic NLG report.
- Plus: £29 per month for one shop, Gemini-polished reports, larger SKU limits, saved history, PDF export, and supplier order summaries.
- Team or multi-site: £49 to £79 per month, with multiple users, multiple shops, and scheduled reports.

At an average revenue per account of £25 per month, 1,000 paying shops would produce £300,000 annual recurring revenue. A 0.5% conversion of the 547,000 wholesale and retail SME population would be about 2,735 customers, or about £820,500 annual recurring revenue at £25 per month. A 1% conversion would be about 5,470 customers, or £1.64 million annual recurring revenue. These numbers should be treated as scenario estimates rather than forecasts; the actual adoption rate would depend on distribution, integrations, trust, and whether owners believe the product saves more money than it costs.

The strongest entry segment is likely shops that already use spreadsheets or simple POS exports but do not use advanced forecasting. These users have enough data to benefit, but not enough existing tooling to make the product redundant. A second attractive segment is retail advisors, accountants, buying groups, or local business support organisations that help multiple small shops. Selling to advisors could reduce customer acquisition cost because one advisor relationship may reach many shops.

The buying trigger would usually be practical rather than strategic. A shop owner may not search for "NLG software", but they may search for help with stock-outs, supplier ordering, slow-moving products, or monthly stock planning. Marketing should therefore avoid academic language and describe the outcome: "know what to order next month from your sales history." For early adoption, the product should provide a sample CSV, a short onboarding checklist, and a clear statement that users can start without connecting their POS. Once trust is built, integrations can become upsell features.

## 3. Competitors

The main competitors fall into five groups.

First, full POS and retail management platforms such as Square, Shopify POS, and Lightspeed. These platforms are strong because they already hold transaction data, product records, payments, and sometimes inventory. Their weakness for this use case is that they are broad systems. They may be more expensive than a small retailer wants, and their reporting can still be technical. Wizard of The Inventory should not compete head-on as a POS replacement. The positioning should be "forecasting and explanation for the systems you already use."

Second, inventory planning and enterprise retail tools. These can offer demand forecasting, purchase ordering, supplier management, and multi-location optimisation. They are powerful but often built for larger operations with cleaner data, dedicated staff, and greater budgets. A small shop owner does not necessarily need automated purchase orders, warehouse management, and complex integrations. They need to know what to buy next month and why. Wizard of The Inventory can win by being simpler, cheaper, and more understandable.

Third, spreadsheets. Excel or Google Sheets are the most realistic competitor for many small businesses. A spreadsheet is flexible, familiar, and cheap. However, spreadsheets are fragile: formulas can break, charts need manual setup, and interpreting trends still depends on the user's confidence. Wizard of The Inventory can import spreadsheet-style data but remove the need for the owner to build forecasting formulas or write explanations.

Fourth, general LLMs such as Gemini or ChatGPT. A user could upload data and ask a chatbot for advice. The problem is repeatability. The user must know what columns to provide, how to prompt the model, how to check calculations, and how to turn the answer into a plan. A general chatbot may produce impressive text while making hidden assumptions. Wizard of The Inventory adds value by using a fixed data schema, deterministic calculations, visualisations, reorder logic, data stability labels, and a constrained LLM step. The system can also preserve the same report structure each month, making outputs comparable over time.

Fifth, human advisors and accountants. These can provide high-quality advice, but manual review is expensive and not always timely. Wizard of The Inventory does not replace strategic advice from an accountant or retail consultant; it automates the routine monthly monitoring that is too small to justify a consulting engagement. The best commercial route may actually partner with advisors, giving them a tool for their clients.

Wizard of The Inventory's differentiation is therefore:

- It focuses on small shop owners rather than analysts.
- It makes the recommendation explainable.
- It combines charts, reorder quantities, and NLG in one workflow.
- It can use Gemini without making Gemini responsible for the underlying arithmetic.
- It is designed as an add-on, not a disruptive replacement for existing shop systems.

## 4. Cost and ROI

The prototype can be built cheaply because it uses Streamlit, pandas, Plotly, and optional Gemini API access. A production product would still need more engineering than the prototype. It would need authentication, data storage, account management, billing, audit logs, error handling, data privacy controls, automated tests, deployment automation, monitoring, and probably integrations with POS export formats.

An MVP build estimate:

- Product design and validation: £8,000 to £15,000.
- Engineering: £45,000 to £80,000 for a small team building the web app, forecasting pipeline, report generation, file import, user accounts, and deployment.
- QA, security review, and documentation: £8,000 to £15,000.
- Launch website, onboarding material, and initial marketing: £7,000 to £20,000.
- Contingency: £10,000 to £20,000.

This gives a reasonable MVP cost range of about £78,000 to £150,000. The lower end assumes a lean team and limited integrations; the higher end assumes stronger production readiness and more design work. Staff cost is the biggest driver. UK software developer compensation benchmarks commonly sit around the mid-£50,000 range for median annual pay, before employer overheads and contractor premiums.[^ashe]

Monthly operating costs would include hosting, database, backups, email, monitoring, support, analytics, and LLM usage. The LLM cost is likely to be small for this use case. Google lists Gemini 2.5 Flash at $0.30 per million text/image/video input tokens and $2.50 per million output tokens on the paid standard tier.[^gemini-pricing] If one report used 2,000 input tokens and 800 output tokens, the model cost would be roughly $0.0006 for input plus $0.0020 for output, about $0.0026 per report before any other Google fees. Even 10,000 reports per month would be about $26 in core model usage at that size. The real cost is more likely to be engineering, customer support, hosting, and acquisition.

A simple ROI scenario:

- Build cost: £100,000.
- Ongoing operating cost after launch: £6,000 per month.
- Average subscription revenue: £25 per month.
- Gross margin before support and acquisition: high, because LLM and hosting cost per report is low.

At 500 customers, monthly recurring revenue is £12,500. If operating cost is £6,000, the product has £6,500 contribution before marketing and debt repayment. At 1,000 customers, monthly recurring revenue is £25,000, leaving £19,000 before customer acquisition and further development. With stable 1,000-customer revenue, the £100,000 build cost could be recovered in roughly six to nine months after launch, depending on marketing spend and churn. With only 250 customers, revenue would be £6,250 per month, which may barely cover support and hosting. The commercial risk is therefore not technical cost; it is acquiring enough paying shops at low cost.

The key ROI argument for customers is also important. If the product costs £29 per month, it only needs to prevent a small amount of waste or missed sales to justify itself. For example, a shop that avoids £100 of dead stock or captures £100 of sales that would have been lost through stock-outs has already created more value than the monthly subscription. The report should make this value visible by showing forecast revenue, urgent stock-up items, and possible overstock.

Risks:

- Data quality: many small shops may have incomplete or inconsistent sales records.
- Trust: owners may not trust a forecast unless it is explainable.
- Seasonality: short data histories may miss holidays, weather, and local events.
- Integrations: CSV upload is easy for a prototype but integrations may become necessary.
- Competition: POS vendors could add clearer AI summaries to their existing products.
- Privacy: sales data may be commercially sensitive, so users need clear data handling terms.

Mitigations:

- Keep the deterministic forecast visible and downloadable.
- Show data stability labels and data warnings.
- Start with CSV upload, then add integrations only for the most requested systems.
- Use Gemini as an optional language layer and never as the only calculation engine.
- Offer a free tier or free trial to reduce adoption friction.

## 5. Summary and Future Expansion

Wizard of The Inventory is a commercially plausible NLG product because it addresses a frequent, concrete decision: what should a small shop stock next month? The market is large enough to support a niche product. GOV.UK data shows hundreds of thousands of UK wholesale and retail SMEs, while competitor pricing shows that small retailers already pay for tools when the value is clear. The product should not be positioned as a broad POS system. Its sharper position is a low-cost forecasting and explanation layer for owners who already have sales data but lack time or confidence to interpret it.

The product's USP is the combination of structured forecasting and owner-friendly NLG. A general chatbot can produce text, and a spreadsheet can hold data, but Wizard of The Inventory turns routine sales history into a repeatable stock-planning workflow. The deterministic NLG layer supports trust and assessment relevance, while Gemini can add fluent language generation once the numbers are already computed.

The commercial case depends on discipline. The product should not become a general retail operating system too early. The first release should win one job clearly: help the owner place a better monthly order. That keeps the interface simple, the marketing message clear, and the data requirements realistic. If the system can repeatedly save an owner time, avoid a few stock-outs, and reduce unnecessary overstock, the subscription price becomes easier to justify.

The best first product is a monthly stock planner with CSV upload, forecast graphs, reorder quantities, and a plain-language report. Future versions could add:

- POS integrations with Square, Shopify, Lightspeed, and EPOS exports.
- Supplier order drafting and email generation.
- Seasonal event calendars for holidays, weather, school terms, and local events.
- Waste tracking for perishable products.
- Multi-language reports for shop owners whose first language is not English.
- Voice summaries for mobile use.
- Advisor dashboards for accountants or retail support organisations managing many shops.
- Benchmarking across similar shops, if privacy and consent allow.

The prototype included in this project is intentionally narrower than the full product vision. It proves the key idea: sales data can be converted into forecasts, graphs, stock recommendations, and useful natural-language summaries in a way that a non-technical shop owner can understand.

## References

[^gov-bpe]: Department for Business and Trade, "Business population estimates for the UK and regions 2025: statistical release", published 2 October 2025. https://www.gov.uk/government/statistics/business-population-estimates-2025/business-population-estimates-for-the-uk-and-regions-2025-statistical-release

[^gov-industries]: Department for Business and Trade, same release, "Industries" section: Wholesale and Retail Trade had 547,000 SMEs at the start of 2025. https://www.gov.uk/government/statistics/business-population-estimates-2025/business-population-estimates-for-the-uk-and-regions-2025-statistical-release

[^crr]: Insight DIY, "CRR: 2024 Retail Job Losses And Store Closures", summarising Centre for Retail Research data. https://www.insightdiy.co.uk/news/crr-2024-retail-job-losses-and-store-closures/14569.htm

[^brc]: British Retail Consortium, "BRC Retail Crime Survey 2025". https://brc.org.uk/news-and-events/news/operations/2025/ungated/brc-retail-crime-survey-2025/

[^square]: Square UK, "Pricing | Retail Point of Sale". https://squareup.com/gb/en/point-of-sale/retail/pricing

[^shopify]: Shopify UK, "Pricing". https://www.shopify.com/uk/pricing

[^lightspeed]: Lightspeed UK, "ePOS Retail System Pricing and Fees". https://www.lightspeedhq.com/uk/pos/retail/pricing/

[^ashe]: Office for National Statistics, "Employee earnings in the UK: 2025". https://www.ons.gov.uk/releases/employeeearningsintheuk2025

[^gemini-pricing]: Google AI for Developers, "Gemini Developer API pricing", Gemini 2.5 Flash section. https://ai.google.dev/gemini-api/docs/pricing?hl=en
