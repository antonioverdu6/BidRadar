# Economic Yield & Valuation Strategy (Movable Property)

This document defines how the pipeline calculates the economic feasibility, target bid price, and profitability score for each movable property auction.

---

## 1. Key Auction Parameters

The BOE auction schema provides several financial fields:
*   `valuation_amount` ($V$): The official appraisal price set by the court. *Warning: Often outdated or inflated.*
*   `claim_amount` ($C$): The debt amount being claimed.
*   `minimum_bid` ($M$): The minimum starting bid (if set; often €0.00 for movable property).
*   `deposit_amount` ($D$): The 5% guarantee deposit required to participate.

---

## 2. Dynamic Estimation Variables (Extracted via LLM)

Since official appraisal values ($V$) are unreliable, we use Gemini to extract/estimate:
*   `estimated_market_value` ($EMV$): The current second-hand market value of the asset based on its brand, model, specifications, and physical condition.
*   `liquidity_category`: 
    *   `HIGH` (e.g., Consumer electronics, laptops, smartphones): High-turnover, easy to sell.
    *   `MEDIUM` (e.g., Textiles, power tools, commercial equipment): Moderately fast sale.
    *   `LOW` (e.g., Office furniture, heavy industrial machinery): Slow sale, high storage overhead.

---

## 3. Financial Formulas

### A. Expected Bid Price ($EBP$)
If a minimum bid is set, we must start there. Otherwise, in Spanish judicial auctions, movable property is typically awarded if the bid reaches **50% of the official valuation**:

$$EBP = \max(M, V \times 0.50)$$

### B. Estimated Transaction Costs ($ETC$)
Includes transfer taxes (ITP/TPO typically 4-10% for movable goods) and general administrative overhead. We use a conservative default of **10% of the acquisition price**:

$$ETC = EBP \times 0.10$$

### C. Estimated Logistics Costs ($ELC$)
Movable property must be collected from physical depositories. Logistics costs scale with volume and weight:
*   `HIGH` Liquidity (e.g., Electronics): **€20** (Small package, easy transport)
*   `MEDIUM` Liquidity (e.g., Textiles, tools): **€100** (Requires a car/small van)
*   `LOW` Liquidity (e.g., Furniture, Machinery): **€350** (Requires a truck and professional movers)

### D. Expected Net Profit ($ENP$)
The estimated net margin before taxes on income:

$$ENP = EMV - (EBP + ETC + ELC)$$

### E. ROI (Return on Investment)

$$ROI = \frac{ENP}{EBP + ETC + ELC} \times 100$$

---

## 4. Opportunity Classification (The Profitability Score)

We classify opportunities into tiers based on **ROI** and **Net Profit ($ENP$)** to filter out low-value auctions:

| Tier | Condition | Action |
|---|---|---|
| **Tier 1 (GOLD)** | $ROI \ge 50\%$ AND $ENP \ge €500$ | **Instant Alert** (Push notification/Email) |
| **Tier 2 (SILVER)** | $ROI \ge 30\%$ AND $ENP \ge €200$ | **Daily Digest** (Add to daily list) |
| **Tier 3 (TRASH)** | $ROI < 30\%$ OR $ENP < €200$ | **Discard / Store** (Do not alert) |
