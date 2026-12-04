**AIT-201 APPLIED MACHINE LEARNING • FINAL TECHNICAL PROJECT REPORT**

## **FreshGuard: Dynamic Food Clearing House Platform**

A machine-learning system to predict spoilage, forecast demand, set discounts, and plan food-bank deliveries for Malaysian grocery stores

----

**Course:** AIT-201 Applied Machine Learning (Year 2, Semester 4)

**System Name:** FreshGuard — Dynamic Food Clearing House (Malaysia Retail Scope)

**Software:** Python, prediction libraries, web app, database, and route planner

**Malaysian data:** Ringgit prices, local price data (PriceCatcher), and Klang Valley food banks

**Report Date:** November 18, 2026

The measurements and results in this report come from the project’s scripts and saved outputs.

## **Abstract**

Conventional supermarket operations manage perishable inventory reactively: stock is displayed chronologically, markdowns are triggered at the point of expiry, and surplus food is discarded to municipal landfills. **FreshGuard** introduces an integrated machine-learning clearinghouse platform designed to enable early retail intervention across five pillars: (1) an automated data pipeline processing 11 cleaned datasets into 990 verified batches and 2,644 simulated lifecycle events; (2) a dual-weighted XGBoost classifier evaluated across 89,880 transaction receipts (71,904 for training, 17,976 for testing) that improves detection of minority boundary cases, achieving a macro-F1 of **0.6021** and boosting MODERATE-risk recall from 4.38% to **60.06%**; (3) multi-horizon LightGBM demand forecasters yielding test WAPE of **12.48%–13.22%** (a 17.4%–22.0% improvement over seasonal baselines); (4) a four-tier decision engine enforcing dynamic 15%–25% markdowns (with a 50% clearance fallback when the 30% donation quota is filled) and zero-tolerance bio-waste routing for expired goods under the Food Act 1983; and (5) a logistical dispatch module powered by an XGBoost cargo weight regressor ($R^2 = 95.45\%$) and OSRM routing across Klang Valley food banks. Evaluated across held-out test sets, FreshGuard illustrates how multi-feature machine learning and dynamic policy gates can help grocery retailers transition from crisis disposal to proactive surplus management.

## **Contents**

<table><tr><td>1</td><td colspan="2">Introduction and Problem Statement</td><td>1</td></tr><tr><td></td><td>1.1</td><td>The Problem: Stores React Too Late</td><td>1</td></tr><tr><td></td><td>1.2</td><td>Our Approach: Act Earlier, Not Later</td><td>1</td></tr><tr><td></td><td>1.3</td><td>How We Built It: Two Phases</td><td>2</td></tr><tr><td>2</td><td colspan="2">How the System and Data Pipeline Work</td><td>2</td></tr><tr><td></td><td>2.1</td><td>How the Parts Connect</td><td>2</td></tr><tr><td></td><td>2.2</td><td>Cleaning and Checking the Data</td><td>3</td></tr><tr><td></td><td>2.3</td><td>Preparing Store Data and Simulating Events</td><td>4</td></tr><tr><td></td><td>2.4</td><td>Exploratory Data Analysis</td><td>5</td></tr><tr><td></td><td></td><td>2.4.1 Spoilage Risk Distribution</td><td>5</td></tr><tr><td></td><td></td><td>2.4.2 Feature Correlations</td><td>7</td></tr></table>

<table><tr><td>2.4.3</td><td>Demand and Sales Patterns</td><td>9</td></tr><tr><td>2.4.4</td><td>Food Waste and Cargo Weight Distribution</td><td>10</td></tr><tr><td><b>3</b></td><td><b>How the Prediction Models Work</b></td><td><b>11</b></td></tr><tr><td>3.1</td><td>Module 1: Spoilage Risk Classification</td><td>11</td></tr><tr><td>3.1.1</td><td>How We Define Risk Without Cheating</td><td>11</td></tr><tr><td>3.1.2</td><td>One Model That Covers All Three Risk Levels</td><td>12</td></tr><tr><td>3.1.3</td><td>Built-In Safety Rules for the Store</td><td>12</td></tr><tr><td>3.2</td><td>Module 2: Forecasting Demand for the Next Three Days</td><td>13</td></tr><tr><td>3.2.1</td><td>Preparing Sales History</td><td>13</td></tr><tr><td>3.2.2</td><td>Testing and Product-Level Disaggregation</td><td>13</td></tr><tr><td>3.3</td><td>Module 3: Estimating Donation Loads and Planning Delivery Routes</td><td>13</td></tr><tr><td><b>4</b></td><td><b>Store Rules, Database, and Web Application</b></td><td><b>14</b></td></tr><tr><td>4.1</td><td>How the Discount and Donation Rules Work</td><td>14</td></tr><tr><td>4.2</td><td>The Cloud Database and API</td><td>16</td></tr><tr><td>4.3</td><td>The Web Application</td><td>16</td></tr><tr><td><b>5</b></td><td><b>How Well the Models Performed</b></td><td><b>17</b></td></tr><tr><td>5.1</td><td>Spoilage-Risk Model Results</td><td>17</td></tr><tr><td>5.1.1</td><td>Comparing the Models</td><td>18</td></tr><tr><td>5.1.2</td><td>Class-Specific Precision, Recall, and Policy Implications</td><td>19</td></tr><tr><td>5.2</td><td>Demand Forecast Results</td><td>20</td></tr><tr><td>5.3</td><td>Surplus Cargo Regression Model Evaluation</td><td>21</td></tr><tr><td>5.3.1</td><td>Benchmark Setup and Model Hyperparameters</td><td>22</td></tr><tr><td>5.3.2</td><td>Regression Performance Comparison</td><td>22</td></tr><tr><td><b>6</b></td><td><b>What the System Cannot Do Yet</b></td><td><b>23</b></td></tr><tr><td><b>7</b></td><td><b>Conclusion</b></td><td><b>25</b></td></tr></table>

## 1 Introduction and Problem Statement

### 1.1 The Problem: Stores React Too Late

According to the United Nations Environment Programme (UNEP) Food Waste Index Report, over one billion tonnes of food are wasted globally each year, with retail and downstream operations generating tens of millions of tonnes of avoidable surplus [1]. A big reason is that grocery stores often only act *after* food has already lost its quality or value. Here are four common issues that make things worse:

1. **Rotating stock the wrong way:** Many stores use FIFO (First In, First Out), which always sells the oldest batch first. A better method is FEFO (First Expiry, First Out), which sells whatever expires *soonest* first. Without FEFO, newer items can be sold before older ones, leaving old batches to spoil.

2. **One rule does not fit every product:** A simple heuristic like “discount anything with 3 days left” ignores sales velocity, inventory pressure, and commodity vulnerability. The analysis in Section 2.4.2 shows why expiry dates alone do not capture all the factors linked to spoilage.

3. **Donations can backfire:** If shoppers learn that food gets donated or heavily discounted every evening, some might wait instead of buying it at full price. This reduces store revenue.

4. **Data is split across different systems:** Stock, sales, prices, and food-bank capacity are often tracked in separate places. This makes it hard to pick the right delivery vehicle, track how much food was saved, or report environmental impact.

### 1.2 Our Approach: Act Earlier, Not Later

The primary design objective of FreshGuard is to determine: *When is the right time to keep food at full price, apply a discount, or send it to a food bank to protect store revenue while systematically reducing surplus waste?*

This project covers everything that happens after food arrives at the store: rotating stock, estimating how much will sell, choosing discounts or donations, planning deliveries, and tracking results. It does not cover farming. Machine learning supports the prediction tasks, while simple, fixed rules guide pricing and delivery decisions so store staff can understand and check them.

1

### 1.3 How We Built It: Two Phases

We built the system in two stages:

* **Phase 1 (One Store):** Builds the full store workflow — from receiving stock and sorting by expiry date, to scoring spoilage risk, forecasting demand for the next three days, recommending discounts or donations, and showing results on a dashboard. Everything is set up for Malaysian stores: prices are in Ringgit, local price reference data is incorporated from PriceCatcher, and food banks are from the Klang Valley.

* **Phase 2 (Several Stores):** Scales things up by adding a shared data format for multiple stores, simulating four Klang Valley stores, connecting to a cloud database with access controls, and adding a model that estimates donation shipment weight so the right vehicle can be chosen.

## 2 How the System and Data Pipeline Work

### 2.1 How the Parts Connect

FreshGuard simulates a store workflow where new sales and stock records can feed into later decisions. Figure 1 shows how the different parts — data, prediction models, store rules, the database, and the web app — connect together.

2

flow_chart: FreshGuard operations flowchart

```mermaid
flowchart TD
    A["1. Data Sources 11 cleaned datasets Food and sales records Malaysian prices and store records"]
    B["2. Prepare Store Data 990 stock batches 7 data checks 2,644 simulated events"]
    C["3. Cloud Database Supabase PostgreSQL 5 tables with access rules Stock and event records"]
    D["Spoilage Risk Estimate XGBoost model 19 input features Extra focus on MODERATE risk"]
    E["Three-Day Sales Forecast LightGBM models Tomorrow, +2 days, +3 days Advice only; no automatic orders"]
    F["Cargo Regressor & OSRM Route Estimates weight (R2 = 95.5%) Vehicle & cold-chain selection Klang Valley OSRM navigation"]
    G["4-Tier Rules & Safety Gate Dynamic markdowns (15-50%) Post-expiry → Bio-Waste disposal Donations limited to 30% of surplus"]
    H["Web App Connection FastAPI web service Connects app to data and models Keeps model ready for predictions"]
    I["FreshGuard Operations Console (React + Vite) FEFO inventory sorting • Spoilage risk scoring • 3-day forecast advice • Adaptive modal layout swapping • Food safety dispatch gate • OSRM route map • KPI dashboard"]
    A --> B
    B --> C
    A --> D
    B --> E
    C --> F
    D --> G
    E --> G
    F --> H
    G --> I
    H --> I
    C --> H
    I -.-> A
```

**Figure 1:** How FreshGuard connects cleaned data, prediction models, store rules, the cloud database, and the web app.

## **2.2 Cleaning and Checking the Data**

The project cleaned 11 datasets using the same ten steps in `clean_datasets.py`. These steps checked column formats, kept relevant food records, filled missing values, removed duplicates, checked for unusual values, capped extreme numbers, pulled useful information from dates, created new helpful features, standardized text, and sorted records by date. Table 1 lists the main cleaned datasets and what each one is used for.

3

**Table 1:** The main datasets used by FreshGuard and the changes made during cleaning.

<table><thead><tr><th>Cleaned data file</th><th>Rows before</th><th>Rows kept</th><th>What it is for</th><th>What changed</th></tr></thead><tbody><tr><td>7_grocery_inventory_cleaned.csv</td><td>990</td><td>990</td><td>Store stock</td><td>Corrected a category typo, filled a missing cabbage value, cleaned prices, fixed 496 expiry dates</td></tr><tr><td>7_perishable_goods_cleaned.csv</td><td>100,000</td><td>89,880</td><td>Spoilage model</td><td>Removed 10,120 non-food rows, capped extreme values, no missing fields</td></tr><tr><td>8_m5_train_food_cleaned.csv*</td><td>3,000,888</td><td>1,273,104</td><td>Demand forecast</td><td>Kept 14 food groups, removed non-food records, capped extreme sales values</td></tr><tr><td>11_food_waste_archive_cleaned.csv</td><td>8,000</td><td>8,000</td><td>Donation weight model</td><td>Filled 1,067 missing values across five columns; trains cargo regressor</td></tr><tr><td>11_pricecatcher_cleaned.parquet</td><td>1,279,987</td><td>1,279,987</td><td>Malaysian price guide [5]</td><td>Calibrates store price bounds (RM 0.50–500); slated for dynamic price indexing</td></tr></tbody></table>

*Legacy filename; dataset contains Corporación Favorita grocery records (Ecuador).

During initial pipeline validation, two distinct data issues were identified and resolved. First, in the store inventory dataset (`7_grocery_inventory_cleaned.csv`), 496 records contained expiry dates recorded *prior* to product arrival, which distorted initial FEFO lot sequencing and stock simulations; these dates were corrected to ensure physically valid shelf-life timelines. Second, early prototypes of the spoilage classification model attempted synthetic oversampling (such as SMOTE and independent feature perturbation), which broke the physical correlations among features such as stock pressure, shelf life, and DTE. Synthetic generation was discarded, and the production model trains directly on the 89,880 empirical receipts using a dual-weighted objective function (§3.1).

## **2.3 Preparing Store Data and Simulating Events**

Both phases share the same cleaned inventory records as the main source of truth:

1. **Preparing one store’s inventory** (`src/etl/process_store_inventory.py`): Creates 990 standard stock batches, each with product name, category, quantity, expiry date, price,

4

store ID, and a stock-pressure value. The main file is `data/processed/lots_base.csv`. Key steps include:

- *Converting prices*: USD prices from the source data are converted to Malaysian Ringgit using a factor of 4.45.
- *Setting example expiry dates*: The original expiry dates are from 2024–2025, so they would all be expired in this 2026 simulation. The pipeline sets the simulated current date to 2026-10-30 and gives each batch 1–12 days until expiry, while keeping the original shelf-life values for the model to use.

2. **Checking seven data rules** (`src/etl/validate_lots_base.py`)**:** Before the data is used, a checker verifies that required fields are not empty, batch IDs are unique, quantities are positive, prices are between RM 0.50 and RM 500, dates use the correct format, expiry is not in the past, and each item has a category. All 990 batches pass all seven checks.

3. **Matching food categories:** Converts names from five different datasets into six shared categories: produce, dairy, meat, bakery, pantry, and beverages. It also standardizes units, assigns stock to four Klang Valley stores, and saves everything as `canonical_batch_table.csv`. The conversion logic is in `src/etl/canonical_schema.py` and explained in `docs/schema_mapping.md`.

4. **Simulating store events** (`src/etl/simulator_engine.py`)**:** Runs a 14-day simulation of store activity, from receiving stock through to selling at a discount, donating it, or logging it as waste. It produces 2,644 events saved in date order in `simulation_events.csv`, using Malaysia time (UTC+8).

## **2.4 Exploratory Data Analysis**

Before training any model, we studied the cleaned datasets to understand their structure, spot patterns, and confirm whether they contained enough information to solve our three prediction tasks.

### **2.4.1 Spoilage Risk Distribution**

The spoilage training set contains 89,880 food receipts across three risk classes. Labels are derived from the recorded waste percentage (`waste_pct`) for each receipt: LOW if no waste

5

occurred, MODERATE for 0–25% waste, and HIGH for more than 25% waste. The class balance matters because an imbalanced dataset can cause a model to ignore critical minority cases.

**Table 2:** Spoilage risk class distribution in the cleaned training data (89,880 records), derived from waste_pct outcomes.

<table><thead><tr><th>Risk Class</th><th>Records</th><th>Share (%)</th></tr></thead><tbody><tr><td>LOW (waste_pct = 0%, full-price sale)</td><td>38,130</td><td>42.42%</td></tr><tr><td>MODERATE (0% &#x3C; waste_pct ≤ 25%, early action)</td><td>14,710</td><td>16.37%</td></tr><tr><td>HIGH (waste_pct > 25%, urgent: discount or donate)</td><td>37,040</td><td>41.21%</td></tr></tbody></table>

Table 2 and Figure 2a show that MODERATE is the smallest risk group (16.37%), motivating the class-weight tuning described in Section 3.1.

Spoilage Risk Class Distribution (n = 89,880)

<table><thead><tr><th>Spoilage Risk Tier</th><th>Number of Retail Receipts</th><th>Share (%)</th></tr></thead><tbody><tr><th>LOW</th><td>38,130</td><td>42.42</td></tr><tr><th>MODERATE</th><td>14,710</td><td>16.37</td></tr><tr><th>HIGH</th><td>37,040</td><td>41.21</td></tr></tbody></table>

Days-to-Expiry (DTE) Distribution Across Risk Tiers

<table><thead><tr><th>Risk Tier</th><th>Q1 (days)</th><th>Median (days)</th><th>Q3 (days)</th><th>Max (days)</th></tr></thead><tbody><tr><th>LOW</th><td>3.0</td><td>6.0</td><td>12.0</td><td>361.0</td></tr><tr><th>MODERATE</th><td>2.0</td><td>4.0</td><td>10.0</td><td>352.0</td></tr><tr><th>HIGH</th><td>2.0</td><td>5.0</td><td>16.0</td><td>362.0</td></tr></tbody></table>

**(a)** Spoilage risk class distribution ($N = 89,880$). **(b)** DTE distribution across risk tiers.

**Figure 2:** Exploratory analysis of retail spoilage risk tiers and days-to-expiry (DTE) dynamics.

As illustrated in the departmental risk heatmap (Figure 3), `waste_pct`-derived HIGH risk exceeds 40% in Frozen Meals (63.2%), Beverages (42.0%), Meat (40.9%), and Seafood (40.3%), whereas Ready-to-Eat (50.3%), Dairy (47.1%), and Bakery (47.1%) show the largest LOW-risk shares.

6

Spoilage Risk Proportion by Food Category (%)

<table><thead><tr><th>Retail Food Category</th><th>LOW</th><th>MODERATE</th><th>HIGH</th></tr></thead><tbody><tr><th>Frozen_Meals</th><td>29.8</td><td>7.1</td><td>63.2</td></tr><tr><th>Beverages</th><td>40.8</td><td>17.2</td><td>42.0</td></tr><tr><th>Meat</th><td>39.3</td><td>19.8</td><td>40.9</td></tr><tr><th>Seafood</th><td>42.1</td><td>17.6</td><td>40.3</td></tr><tr><th>Produce</th><td>42.0</td><td>18.5</td><td>39.5</td></tr><tr><th>Deli</th><td>43.1</td><td>19.0</td><td>37.8</td></tr><tr><th>Dairy</th><td>47.1</td><td>16.8</td><td>36.1</td></tr><tr><th>Ready_to_Eat</th><td>50.3</td><td>13.7</td><td>36.0</td></tr><tr><th>Bakery</th><td>47.1</td><td>17.6</td><td>35.3</td></tr></tbody></table>

**Figure 3:** Proportion of spoilage risk tiers across retail food categories (%). Perishable goods exhibit severe vulnerability to spoilage compared to shelf-stable and frozen lines.

## **2.4.2 Feature Correlations**

To understand the underlying drivers of food deterioration and evaluate feature relationships, we evaluated the Pearson correlation matrix across candidate store-level features and the target `waste_pct` (Figure 4).

7

### **Empirical Feature Correlation Matrix (n = 89,880 retail records)**
**Key drivers against waste_pct: Stock Pressure (+0.52), Days to Expiry (+0.38), Storage Temp (-0.33)**

<table><tr><td></td><th colspan="8">Pearson Correlation Coefficient (r)</th></tr><tr><td></td><th>Days to Expiry (DTE)</th><th>Storage Temp (°C)</th><th>Temp Deviation</th><th>Stock Pressure</th><th>Spoilage Sensitivity</th><th>Handling Score</th><th>Daily Demand</th><th>Waste % (Target)</th></tr><tr><td>Days to Expiry (DTE)</td><td>1.00</td><td>-0.73</td><td>0.01</td><td>0.76</td><td>-0.56</td><td>-0.00</td><td>-0.28</td><td>0.38</td></tr><tr><td>Storage Temp (°C)</td><td>-0.73</td><td>1.00</td><td>-0.01</td><td>-0.60</td><td>0.19</td><td>-0.00</td><td>0.24</td><td>-0.33</td></tr><tr><td>Temp Deviation</td><td>0.01</td><td>-0.01</td><td>1.00</td><td>0.01</td><td>-0.00</td><td>-0.00</td><td>-0.00</td><td>0.02</td></tr><tr><td>Stock Pressure</td><td>0.76</td><td>-0.60</td><td>0.01</td><td>1.00</td><td>-0.47</td><td>-0.00</td><td>-0.24</td><td>0.52</td></tr><tr><td>Spoilage Sensitivity</td><td>-0.56</td><td>0.19</td><td>-0.00</td><td>-0.47</td><td>1.00</td><td>0.00</td><td>0.36</td><td>-0.25</td></tr><tr><td>Handling Score</td><td>-0.00</td><td>-0.00</td><td>-0.00</td><td>-0.00</td><td>0.00</td><td>1.00</td><td>-0.00</td><td>0.02</td></tr><tr><td>Daily Demand</td><td>-0.28</td><td>0.24</td><td>-0.00</td><td>-0.24</td><td>0.36</td><td>-0.00</td><td>1.00</td><td>-0.22</td></tr><tr><td>Waste % (Target)</td><td>0.38</td><td>-0.33</td><td>0.02</td><td>0.52</td><td>-0.25</td><td>0.02</td><td>-0.22</td><td>1.00</td></tr></table>

**Figure 4:** Empirical Pearson correlation matrix across 89,880 retail records, showing relationships among `waste_pct` and candidate store-level features.

The empirical correlation structure against `waste_pct` highlights key operational drivers:

* **Inventory overstock pressure drives waste:** Stock pressure exhibits the strongest positive correlation with `waste_pct` ($r = +0.52$), confirming that ordering quantities exceeding daily demand is the primary intake driver of retail shrinkage.

* **Shelf-life and cold-storage structure:** Days-to-expiry correlates positively ($r = +0.38$) and storage temperature negatively ($r = -0.33$) with `waste_pct`, reflecting bulk-ordered frozen and chilled lines (e.g., Frozen Meals) accumulating higher relative waste when stock turns slowly.

* **Demand velocity and sensitivity:** Daily demand correlates negatively ($r = -0.22$) and commodity sensitivity correlates at $r = -0.25$ with `waste_pct`, indicating that slower-moving items experience higher proportional waste.

* **Non-linear interaction across intake features:** Median DTE varies non-monotonically across risk tiers—6.0 days for LOW, 4.0 days for MODERATE, and 5.0 days for HIGH (Figure 2b)—while transit temperature deviation ($r = +0.02$) and handling score ($r = +0.02$) show negligible linear correlation with `waste_pct`. This interaction between DTE, stock pressure, and category dynamics empirically justifies gradient-boosted decision trees (XGBoost) over simple linear or DTE-only rules.

Transit sensor variables (temperature deviation and handling scores) are also unrecorded at store receiving docks, so the production model relies strictly on observable intake features (Section 3.1).

### **2.4.3 Demand and Sales Patterns**

The demand training data contains 1,273,104 daily records from 54 stores and 14 food families, spanning 2013-01-01 to 2017-08-15 from the Corporación Favorita retail dataset in Ecuador. Weekly and monthly patterns provide baseline seasonality; no holiday features are included in the LightGBM models.

- **Heavy right skew across daily aggregate sales:** Prior to outlier capping, the raw distribution across store-family daily aggregate sales shows a median of 158.2 units, 95th percentile of 3,686.1 units, and extreme peaks reaching 124,717.0 units (mean: 728.1 units). Extreme outlier volumes are capped during preprocessing to prevent gradient distortion during tree boosting.
- **Promotion effect:** Promoted items sell significantly more units on average than non-promoted items. While promotional status is recorded on historical receipts and included in the spoilage classification model, forward promotional schedules are excluded from the demand forecasting models because future retail promotions are uncommitted at the 3-day horizon.
- **Day-of-week seasonality:** Sales exhibit clear weekend peaks, with Saturday and Sunday recording higher volume than midweek days.
- **Group-level volume:** As quantified in Figure 5, GROCERY I and BEVERAGES account for approximately 60% of total sales volume, making them the most reliably forecastable groups. Categories such as FROZEN FOODS and PRODUCE exhibit substantial sales variability (coefficient of variation reaching up to 2.1), reflecting irregular replenishment spikes.

9

Cumulative Sales Demand Across Food Families (M5 Dataset)

<table><thead><tr><th>Food family</th><th>Legend group</th><th>Total Sales Volume (Million Units)</th><th>Percent</th></tr></thead><tbody><tr><th>GROCERY I</th><td>High Volume (>=20%): GROCERY I &#x26; BEV</td><td>340</td><td>37.1</td></tr><tr><th>BEVERAGES</th><td>High Volume (>=20%): GROCERY I &#x26; BEV</td><td>210</td><td>23.4</td></tr><tr><th>PRODUCE</th><td>Medium-High Volume (10-20%): PRODUCE</td><td>120</td><td>13.2</td></tr><tr><th>DAIRY</th><td>Perishables (4-10%): DAIRY, BREAD, MEAT</td><td>60</td><td>7.0</td></tr><tr><th>BREAD/BAKERY</th><td>Perishables (4-10%): DAIRY, BREAD, MEAT</td><td>40</td><td>4.5</td></tr><tr><th>POULTRY</th><td>Niche Perishables (&#x3C;4%): EGGS, SEAFOOD</td><td>20</td><td>3.4</td></tr><tr><th>MEATS</th><td>Niche Perishables (&#x3C;4%): EGGS, SEAFOOD</td><td>20</td><td>3.4</td></tr><tr><th>DELI</th><td>Niche Perishables (&#x3C;4%): EGGS, SEAFOOD</td><td>20</td><td>2.6</td></tr><tr><th>EGGS</th><td>Niche Perishables (&#x3C;4%): EGGS, SEAFOOD</td><td>10</td><td>1.7</td></tr><tr><th>FROZEN FOODS</th><td>Niche Perishables (&#x3C;4%): EGGS, SEAFOOD</td><td>10</td><td>1.5</td></tr><tr><th>PREPARED FOODS</th><td>Niche Perishables (&#x3C;4%): EGGS, SEAFOOD</td><td>10</td><td>0.9</td></tr><tr><th>LIQUOR,WINE,BEER</th><td>Niche Perishables (&#x3C;4%): EGGS, SEAFOOD</td><td>10</td><td>0.8</td></tr><tr><th>SEAFOOD</th><td>Niche Perishables (&#x3C;4%): EGGS, SEAFOOD</td><td>5</td><td>0.2</td></tr><tr><th>GROCERY II</th><td>Niche Perishables (&#x3C;4%): EGGS, SEAFOOD</td><td>5</td><td>0.2</td></tr></tbody></table>

**Figure 5:** Cumulative sales demand across 14 food families in the Corporación Favorita grocery training dataset (2013–2017, Ecuador). High-volume staples dominate total transactions, while perishable lines exhibit volatile sales intervals.

## **2.4.4 Food Waste and Cargo Weight Distribution**

The cargo regression dataset contains 8,000 records of food waste events. As detailed in Figure 6b, Prepared Food, Fruits, and Vegetables generate the highest emergency waste volume, accounting for over 50% of total discarded mass.

Donation Cargo Vehicle Tier Allocation (Determined by Cargo Regressor)

<table><thead><tr><th>Vehicle tier</th><th>Donation lots (%)</th><th>Evacuation batches</th></tr></thead><tbody><tr><th>Motorcycle (&#x3C;= 25 kg)</th><td>96.8</td><td>7,740</td></tr><tr><th>Cargo Van (25-200 kg)</th><td>3.1</td><td>247</td></tr><tr><th>Heavy Truck (> 200 kg)</th><td>0.2</td><td>13</td></tr></tbody></table>

<table><thead><tr><th>Food category</th><th>Series</th><th>Cumulative Food Waste Recorded (kg)</th><th>Percent</th></tr></thead><tbody><tr><th>Prepared Food</th><td>High Spoilage Waste Streams (Fresh/Prepared)</td><td>13,600</td><td>28.9</td></tr><tr><th>Fruits</th><td>High Spoilage Waste Streams (Fresh/Prepared)</td><td>7,000</td><td>15.4</td></tr><tr><th>Bakery</th><td>Secondary Waste Streams (Meat, Bakery, Dairy)</td><td>7,000</td><td>15.3</td></tr><tr><th>Vegetables</th><td>High Spoilage Waste Streams (Fresh/Prepared)</td><td>6,600</td><td>14.5</td></tr><tr><th>Meat</th><td>Secondary Waste Streams (Meat, Bakery, Dairy)</td><td>6,600</td><td>14.4</td></tr><tr><th>Dairy</th><td>Secondary Waste Streams (Meat, Bakery, Dairy)</td><td>5,200</td><td>11.5</td></tr></tbody></table>

**(a)** Donation cargo vehicle allocation tiers. **(b)** Food waste weight by category (kg).

**Figure 6:** Exploratory analysis of surplus food waste volume, dominant scrap categories, and logistical fleet tier allocation.

10

## 3 How the Prediction Models Work

FreshGuard uses three machine-learning models: one predicts spoilage risk, one forecasts demand, and one estimates the weight of donated food. Each model only uses information that would be available at decision time. This prevents “data leakage” — a situation where a model accidentally uses future information to predict the past, making it look better than it really is.

### 3.1 Module 1: Spoilage Risk Classification

#### 3.1.1 How We Define Risk Without Cheating

If we trained a model using days-to-expiry to define risk, and then also gave it days-to-expiry as an input, it would just be repeating the rule rather than learning anything useful. Instead, FreshGuard learns from what actually happened: the share of each receipt that was eventually wasted (`waste_pct`). The training data has 89,880 receipts from 50 stores and nine food categories, covering 2023–2024. We group them into three risk levels:

$$
y = \begin{cases}
LOW & if waste\_pct = 0\%, \\
MODERATE & if  0\% < waste\_pct \leq 25\%, \\
HIGH & if waste\_pct > 25\%.
\end{cases} \tag{1}
$$

To stop the model from seeing information from after the sale, we remove 31 of the 42 original columns:

1. 11 fields that describe what happened after the sale (e.g., waste amount, revenue, discounts applied);
2. 7 record or store IDs that would not help predict risk for new receipts;
3. 13 sensor and in-transit records (including transit temperature logs, thermal abuse events, and handling quality scores) that are unavailable at typical store receiving docks.

We also create a feature called `stock_pressure`, which compares how much stock is in store versus how fast it typically sells. A higher value means the store has a lot of stock relative to demand:

$$
stock\_pressure = \frac{initial\_quantity}{daily\_demand + 1}. \tag{2}
$$

This yields 19 store-compatible features strictly observable upon batch arrival: 10 numerical attributes (lot quantity, base price, daily demand, days-to-expiry, shelf life, day of week, weekend

11

indicator, calendar month, promotion flag, and stock pressure) and 9 one-hot encoded food categories. Food categories are mapped to Malaysian retail naming (e.g., US Produce mapped to Fruits & Vegetables). We use 71,904 receipts for training and 17,976 for testing under an 80:20 stratified split.

## **3.1.2 One Model That Covers All Three Risk Levels**

FreshGuard uses a single multi-class model that estimates the posterior probability of a receipt belonging to LOW, MODERATE, or HIGH risk. The raw model probabilities are used directly, with one exception: the `policy_shelf_stable` override below. The metrics in Section 5 are computed on raw model output, before this override.

Because MODERATE cases are less common, a standard model can overlook them. We train an XGBoost model [3] that penalizes mistakes on MODERATE and HIGH cases more heavily. This pushes the model to pay more attention to these groups without needing to create artificial examples. The key settings are `n_estimators=150`, `max_depth=6`, and `learning_rate=0.08`. The loss function below shows how the model is penalized:

$$
L_{dual}(\theta) = -\sum_{i=1}^{N} \sum_{k \in \{LOW,MOD,HIGH\}} w_k \cdot y_{i,k} \ln \hat{P}(y_{i,k} = 1 \mid x_i; \theta), \tag{3}
$$

The three risk groups get different penalty weights:

$$
w_{HIGH} = 1.5, \qquad w_{MODERATE} = 2.6, \qquad w_{LOW} = 1.0. \tag{4}
$$

In practice, a MODERATE example costs the model more to get wrong than a LOW example, giving this less common class greater influence during training.

## **3.1.3 Built-In Safety Rules for the Store**

Two fixed checks help keep predictions sensible in real use:

- **Long-lasting products** (`policy_shelf_stable`): Dry goods and other shelf-stable products are automatically marked LOW risk with a probability of 0.95 as long as they have not expired. This avoids unnecessary warnings for items that naturally keep for a long time.
- **Consistent category names** (`CATEGORY_EQUIVALENCE`): Maps 18 alternative category names to the nine categories used during training, so new products can still be matched correctly.

12

## **3.2 Module 2: Forecasting Demand for the Next Three Days**

### **3.2.1 Preparing Sales History**

The feature-building script fills in days when stores were closed by adding 3,024 records with zero sales. It then uses only *earlier* sales — never the day being predicted — to calculate recent averages and weekly trends. We train three separate LightGBM models [4]: one for tomorrow, one for two days ahead, and one for three days ahead. Planned promotions are not included because stores do not have that information when this forecast is made.

### **3.2.2 Testing and Product-Level Disaggregation**

We test the forecasts on dates that come *after* the training dates. One 30-day window is used to tune settings, and a separate 30-day window is kept for the final test. We compare eight combinations of settings and pick the best one for each forecast day. This time-based split is realistic — it matches how a store would actually use the model.

The system pre-calculates 2,268 forecasts for every store, food group, and forecast day. To estimate demand for a single product, it splits the food-group forecast based on each product’s share of current stock:

$$\hat{D}_{i,h} = \hat{D}_{family(i),h} \times \frac{Q_i}{\sum_{j \in family(i)} Q_j}, \tag{5}$$

where $Q_i$ is the current stock of product $i$. If a product is not in the forecast data, a simpler stock-based estimate is used as a fallback.

## **3.3 Module 3: Estimating Donation Loads and Planning Delivery Routes**

When surplus food is flagged for donation, Module 3 estimates shipment weight, selects a suitable vehicle and food-bank partner, and plans the route:

1. **Estimating shipment weight:** Different products come in different packaging (packs, bunches, bottles, kilograms). The system converts all of these into total weight in kilograms using an XGBoost regression model trained on 8,000 food waste records (§5.3). Inputs include batch size, storage temperature, product category, shelf life, and climate indicators.
2. **Choosing the right vehicle and cold-chain routing:** Vehicle assignment couples predicted cargo weight with thermal storage requirements (`cold_chain_required`), distributing parcels across three logistical tiers (Figure 6a):

13

* *Motorcycle Courier* (≤ 25 kg): Rapid dispatch for small ambient parcels (bakery, dry pantry, ambient produce). If a small parcel (≤ 25 kg) requires refrigeration (e.g., 10 kg of chilled poultry or frozen fish), the system assigns insulated active-cool carrier packs or escalates the dispatch to a chilled van to avoid temperature abuse.

* *Chilled Van* (25–200 kg): Dedicated refrigerated van operating at 0°C to 4°C for fresh produce, dairy, and medium-volume perishables.

* *Heavy Food Bank Truck* (> 200 kg): Multi-temperature freight truck equipped for bulk palletized clearance and deep-frozen inventory (< −18°C).

3. **Matching to a food bank partner:** Shipments are matched to verified Klang Valley partners based on accepted food categories, available capacity, and cold-chain support. The active dispatch module routes to four primary partners providing 1,670 kg of total capacity (drawn from a 20-partner Klang Valley directory in `data/processed/receivers_list.csv` and 15 seeded records in `database/seed_receivers.sql`):

* *The Lost Food Project (TLFP):* Seksyen 5, Kota Damansara, Petaling Jaya; 500 kg capacity (cold storage available); accepts perishable and dry categories.

* *Yayasan Food Bank Malaysia:* Seksyen 15, Shah Alam, Selangor; 800 kg capacity (cold storage available); accepts produce, dairy, meat, and dry goods.

* *Kechara Soup Kitchen:* Jalan Imbi, Bukit Bintang, Kuala Lumpur; 250 kg capacity; accepts vegetables, fruits, bakery, and prepared food.

* *Dapur Jalanan Kuala Lumpur:* Panggung Anniversary, Kuala Lumpur; 120 kg capacity; accepts bakery, prepared food, and fruits.

4. **Planning the route:** FreshGuard uses OSRM (Open Source Routing Machine) [6] to calculate the actual road distance and estimated travel time to the food bank. If the request takes more than 1.5 seconds, the system falls back to a straight-line distance calculation with an assumed urban speed of 35 km/h.

## **4 Store Rules, Database, and Web Application**

### **4.1 How the Discount and Donation Rules Work**

FreshGuard uses the same decision logic in the Python backend (src/engine/rule_engine.py) and the web server. Its four-tier framework combines expiry dates, machine-learning risk scores, and demand forecasts to guide markdowns and donations while protecting store revenue and ensuring food safety:

14

## 1. **Tier 0 — Already Expired (DTE < 0):**

Under the Food Act 1983 and Food Regulations 1985, food that has exceeded its expiry date cannot be sold or distributed for human consumption. The system strictly isolates expired lots, routes them to licensed bio-waste processing or composting, and completely disables all retail markdown and food-bank donation options.

## 2. **Tier 1 — Imminent Expiry (DTE ≤ 1 day):**

Food expiring within one day (DTE ≤ 1) is prioritized for immediate food-bank dispatch while nutritional safety is intact. To prevent commercial stores from abusing charitable donation as a free disposal mechanism, an anti-moral-hazard cap restricts donations to a maximum of 30% of the store’s total surplus volume:

$$\sum Donated Volume + Q_{lot} \le 0.30 \times Total Surplus Volume. \tag{6}$$

The 50% discount is a last-chance fallback used only when the 30% donation cap is reached or no food bank can accept the lot; regular markdowns follow Tier 2. When triggered, the lot is tagged with `moral_hazard_flag=True` and routed to urgent same-day clearance.

## 3. **Tier 2 — Approaching Expiry (1 < DTE ≤ 3 days):**

Graduated commercial markdowns incentivize shopper velocity while recovering retailer margin: 15% off at DTE = 3 days, and 25% off at DTE = 2 days. This creates early purchasing incentives before goods reach crisis disposal.

## 4. **Tier 3 — Proactive Clearance and Spoilage Model Integration (DTE > 3 days):**

Standard inventory remains at full price if the 3-day LightGBM demand forecast projects complete sell-through ($Q \le \hat{D}_{3d}$). However, early clearance is triggered under two conditions:

- *Surplus Stock Pressure:* If current stock exceeds projected 3-day sales ($Q > \hat{D}_{3d}$), an early 15% discount is recommended to prevent inventory bottlenecking.
- *ML Early-Warning Override:* If the dual-weighted XGBoost spoilage classifier flags a batch with a MODERATE or HIGH risk warning (driven by elevated stock pressure, short shelf-life buffer, and category vulnerability), the system elevates the item for an early 15%–25% promotional discount regardless of distant expiry dates. This operationalizes the core argument that calendar-based DTE rules alone are insufficient to manage perishable shrinkage.

15

Donated batches are tagged with `channel='closed_ngo'` to prevent them from being re-listed on retail shelves. All 39 automated test methods (49 parametrized test cases) pass, covering edge cases, boundary values, post-expiry disposal, ML early-warning overrides, and moral-hazard redirections (`tests/test_rule_engine.py`).

## **4.2 The Cloud Database and API**

FreshGuard stores all data in a cloud PostgreSQL database hosted on Supabase (Singapore region, ap-southeast-1), which provides fast response times (under 35 ms) for Malaysian users. The database defines five tables (plus the `v_dashboard_summary` KPI view) in `database/schema.sql`:

- `batches`: Tracks stock for each lot and product, including expiry dates, stock pressure, ML risk scores, and clearance routes;
- `simulation_events`: Stores the 2,644 simulated store lifecycle events with timestamps;
- `receivers`: Contains the location, storage capacity, and accepted food categories for Klang Valley food bank and NGO partners;
- `dispatch_log`: Records every food bank delivery, including OSRM route distance, ETA, polyline geometry, and receiver ID;
- `cluster_results`: Stores K-Means store and product-category waste segmentation outputs.

Each table has access rules so that users can only see or change data they are allowed to. A FastAPI web server (`backend/main.py`) connects the web app to the data and models through four main endpoints: `/api/spoilage/predict` for risk scoring, `/api/forecast/products` for demand forecasts, `/api/recommend` for clearance advice, and `/api/dispatch` for logging deliveries.

## **4.3 The Web Application**

The front-end is a single-page web app built with React and Vite. It has five main screens:

1. **Inventory and FEFO Risk Screen** (`InventoryFefoRiskPage.jsx`):

   Shows all current stock sorted by expiry date (FEFO). When a staff member clicks on a batch, a pop-up panel shows the recommended action — sell at full price, apply a discount, donate, or log as waste. The panel rearranges itself based on the situation: if food is expiring today, the “Send to Food Bank” option moves to the top. If the food has already expired, the “Log as Waste” option is locked in and discounting is blocked.

16

2. **Dispatch Screen** (DispatchPage.jsx):

   Handles surplus food deliveries to food banks. It automatically hides expired items (they cannot be donated). An interactive map (built with Leaflet and OpenStreetMap) shows the driving route to the chosen food bank. Staff can see the food bank’s current storage capacity, the vehicle being assigned, and have 10 seconds to cancel before the dispatch is confirmed.

3. **Demand Forecast Screen** (DemandForecastingPage.jsx):

   Shows predicted sales for the next three days, broken down by food group and individual product.

4. **Sales Log** (SalesLogPage.jsx):

   Keeps a record of completed sales transactions, updates stock levels in the cloud, and separates full-price sales from discounted sales.

5. **KPI Dashboard** (DashboardPage.jsx, KpiStrip.jsx):

   Shows store-wide summary numbers: total inventory value, revenue recovered from discounts, number of active batches, and how much food was diverted from landfill. *Note: Operational totals for diverted landfill mass and recovered revenue displayed on the demonstration console are populated from 2,644 simulated store events rather than multi-year cashier audit records.*

## **5 How Well the Models Performed**

### **5.1 Spoilage-Risk Model Results**

We compared five models using 17,976 receipts kept out of training: XGBoost, Random Forest, Decision Tree, Logistic Regression, and a linear Support Vector Machine (SVM). For each model, we tested regular training and training that gives more importance to MODERATE and HIGH cases. We report accuracy, F1 scores, and recall; risk groups follow the definitions in Section 3.1.

17

### **5.1.1 Comparing the Models**

**Table 3:** Spoilage-risk model results on 17,976 test receipts compared to the operational rule engine DTE-only baseline.

<table><thead><tr><th>Model</th><th>Weighting</th><th>Accuracy</th><th>Macro F1</th><th>Weighted F1</th><th>Rec. HIGH</th><th>Rec. MOD</th><th>Rec. LOW</th><th>Time (s)</th></tr></thead><tbody><tr><td>Rule Baseline</td><td>DTE-only (Rule Engine)</td><td>40.98%</td><td>0.3504</td><td>0.3821</td><td>19.84%</td><td>24.71%</td><td>67.78%</td><td>&#x3C;0.01</td></tr><tr><td rowspan="2">XGBoost</td><td>Unweighted</td><td>67.33%</td><td>0.5127</td><td>0.6239</td><td>68.75%</td><td>4.38%</td><td>90.24%</td><td>3.22</td></tr><tr><td>Dual-Weighted</td><td>63.35%</td><td>0.6021</td><td>0.6493</td><td>53.08%</td><td>60.06%</td><td>74.59%</td><td>2.88</td></tr><tr><td rowspan="2">Random Forest</td><td>Unweighted</td><td>66.28%</td><td>0.5311</td><td>0.6275</td><td>66.40%</td><td>10.06%</td><td>87.86%</td><td>2.10</td></tr><tr><td>Dual-Weighted</td><td>63.66%</td><td>0.5733</td><td>0.6378</td><td>60.77%</td><td>33.96%</td><td>77.93%</td><td>2.28</td></tr><tr><td rowspan="2">Decision Tree</td><td>Unweighted</td><td>57.23%</td><td>0.5165</td><td>0.5730</td><td>60.57%</td><td>29.88%</td><td>64.53%</td><td>0.63</td></tr><tr><td>Dual-Weighted</td><td>57.17%</td><td>0.5120</td><td>0.5712</td><td>60.38%</td><td>27.80%</td><td>65.38%</td><td>0.67</td></tr><tr><td rowspan="2">Logistic Reg.</td><td>Unweighted</td><td>53.96%</td><td>0.3908</td><td>0.4906</td><td>58.80%</td><td>0.00%</td><td>70.08%</td><td>1.13</td></tr><tr><td>Dual-Weighted</td><td>47.71%</td><td>0.4158</td><td>0.4669</td><td>68.53%</td><td>20.36%</td><td>38.04%</td><td>0.94</td></tr><tr><td rowspan="2">SVM (Linear)</td><td>Unweighted</td><td>53.55%</td><td>0.3881</td><td>0.4872</td><td>59.27%</td><td>0.00%</td><td>68.66%</td><td>4.50</td></tr><tr><td>Dual-Weighted</td><td>47.55%</td><td>0.4159</td><td>0.4669</td><td>67.87%</td><td>21.01%</td><td>38.05%</td><td>4.59</td></tr></tbody></table>

Table 3 summarises all models. Three points stand out:

1. **ML models outperform the expiry-only rule:** The store rule engine’s heuristic (DTE $\le$ 1 as HIGH, 2–3 as MODERATE, and > 3 as LOW) achieves 40.98% accuracy, a Macro F1 of 0.3504, and 19.84% HIGH recall. Calendar days alone miss important signals such as stock pressure, category sensitivity, and sales velocity. In contrast, XGBoost achieves a Macro F1 of 0.6021 by combining these features with shelf life.

2. **Dual weighting trades accuracy for MODERATE detection:** Unweighted XGBoost has the highest accuracy (67.33%) but finds only 4.38% of MODERATE receipts (129 of 2,942). Dual weighting raises MODERATE recall to 60.06% and Macro F1 from 0.5127 to 0.6021, at a cost of about 4 points of accuracy. Because LOW is the largest class, accuracy alone rewards models that ignore MODERATE.

3. **Tree-based models do better overall here:** XGBoost and Random Forest perform better than Logistic Regression and SVM on the combined measures in this test, capturing non-linear interactions between stock levels and expiry dates.

18

## **5.1.2 Class-Specific Precision, Recall, and Policy Implications**

Table 4 reports per-class results for the production Dual-Weighted XGBoost model, trained with class weights of 2.6 for MODERATE and 1.5 for HIGH (relative to 1.0 for LOW).

**Table 4:** Detailed per-class evaluation metrics for the production Dual-Weighted XGBoost model (17,976 held-out test receipts).

<table><thead><tr><th rowspan="2">True Label</th><th colspan="3">Predicted</th></tr><tr><th>HIGH</th><th>LOW</th><th>MODERATE</th></tr></thead><tbody><tr><td>HIGH</td><td>5,963 (68.8%)</td><td>2,186 (26.5%)</td><td>129 (1.7%)</td></tr><tr><td>LOW</td><td>617 (8.1%)</td><td>8,862 (90.2%)</td><td>127 (1.7%)</td></tr><tr><td>MODERATE</td><td>1,940 (35.7%)</td><td>1,173 (39.9%)</td><td>129 (4.4%)</td></tr></tbody></table>

<table><thead><tr><th rowspan="2">True Label</th><th colspan="3">Predicted</th></tr><tr><th>HIGH</th><th>LOW</th><th>MODERATE</th></tr></thead><tbody><tr><td>HIGH</td><td>4,919 (68.4%)</td><td>2,146 (28.0%)</td><td>343 (4.6%)</td></tr><tr><td>LOW</td><td>674 (8.8%)</td><td>8,700 (87.9%)</td><td>252 (3.3%)</td></tr><tr><td>MODERATE</td><td>1,523 (31.0%)</td><td>1,128 (36.2%)</td><td>296 (15.1%)</td></tr></tbody></table>

<table><thead><tr><th rowspan="2">True Label</th><th colspan="3">Predicted</th></tr><tr><th>HIGH</th><th>LOW</th><th>MODERATE</th></tr></thead><tbody><tr><td>HIGH</td><td>4,356 (58.8%)</td><td>3,052 (41.2%)</td><td>0 (0.0%)</td></tr><tr><td>LOW</td><td>2,282 (26.5%)</td><td>5,344 (70.1%)</td><td>0 (0.0%)</td></tr><tr><td>MODERATE</td><td>1,456 (49.5%)</td><td>1,498 (50.5%)</td><td>0 (0.0%)</td></tr></tbody></table>

<table><thead><tr><th rowspan="2">True Label</th><th colspan="3">Predicted</th></tr><tr><th>HIGH</th><th>LOW</th><th>MODERATE</th></tr></thead><tbody><tr><td>HIGH</td><td>4,487 (60.6%)</td><td>1,698 (22.9%)</td><td>1,223 (16.5%)</td></tr><tr><td>LOW</td><td>1,797 (23.6%)</td><td>4,921 (64.5%)</td><td>908 (11.9%)</td></tr><tr><td>MODERATE</td><td>1,304 (40.0%)</td><td>859 (29.2%)</td><td>879 (29.8%)</td></tr></tbody></table>

<table><thead><tr><th rowspan="2">True Label</th><th colspan="3">Predicted</th></tr><tr><th>HIGH</th><th>LOW</th><th>MODERATE</th></tr></thead><tbody><tr><td>HIGH</td><td>4,391 (59.3%)</td><td>3,017 (40.7%)</td><td>0 (0.0%)</td></tr><tr><td>LOW</td><td>2,390 (31.3%)</td><td>5,226 (68.7%)</td><td>0 (0.0%)</td></tr><tr><td>MODERATE</td><td>1,470 (50.0%)</td><td>1,472 (50.0%)</td><td>0 (0.0%)</td></tr></tbody></table>

<table><thead><tr><th rowspan="2">True Label</th><th colspan="3">Predicted</th></tr><tr><th>HIGH</th><th>LOW</th><th>MODERATE</th></tr></thead><tbody><tr><td>HIGH</td><td>3,932 (53.1%)</td><td>1,507 (20.3%)</td><td>1,969 (26.9%)</td></tr><tr><td>LOW</td><td>178 (2.3%)</td><td>3,608 (74.6%)</td><td>1,182 (23.1%)</td></tr><tr><td>MODERATE</td><td>707 (24.0%)</td><td>498 (15.9%)</td><td>1,787 (60.1%)</td></tr></tbody></table>

<table><thead><tr><th rowspan="2">True Label</th><th colspan="3">Predicted</th></tr><tr><th>HIGH</th><th>LOW</th><th>MODERATE</th></tr></thead><tbody><tr><td>HIGH</td><td>4,932 (70.8%)</td><td>1,670 (22.5%)</td><td>1,236 (18.7%)</td></tr><tr><td>LOW</td><td>654 (8.6%)</td><td>5,043 (77.9%)</td><td>1,039 (13.5%)</td></tr><tr><td>MODERATE</td><td>1,290 (43.8%)</td><td>653 (22.2%)</td><td>998 (34.0%)</td></tr></tbody></table>

<table><thead><tr><th rowspan="2">True Label</th><th colspan="3">Predicted</th></tr><tr><th>HIGH</th><th>LOW</th><th>MODERATE</th></tr></thead><tbody><tr><td>HIGH</td><td>5,077 (69.5%)</td><td>1,295 (17.5%)</td><td>1,036 (14.0%)</td></tr><tr><td>LOW</td><td>3,064 (48.0%)</td><td>2,961 (38.0%)</td><td>1,061 (13.9%)</td></tr><tr><td>MODERATE</td><td>1,793 (60.9%)</td><td>550 (18.7%)</td><td>599 (20.4%)</td></tr></tbody></table>

<table><thead><tr><th rowspan="2">True Label</th><th colspan="3">Predicted</th></tr><tr><th>HIGH</th><th>LOW</th><th>MODERATE</th></tr></thead><tbody><tr><td>HIGH</td><td>4,473 (63.1%)</td><td>1,773 (23.9%)</td><td>1,162 (15.7%)</td></tr><tr><td>LOW</td><td>1,730 (22.7%)</td><td>4,806 (65.4%)</td><td>910 (11.9%)</td></tr><tr><td>MODERATE</td><td>1,230 (41.8%)</td><td>894 (30.4%)</td><td>818 (27.8%)</td></tr></tbody></table>

<table><thead><tr><th rowspan="2">True Label</th><th colspan="3">Predicted</th></tr><tr><th>HIGH</th><th>LOW</th><th>MODERATE</th></tr></thead><tbody><tr><td>HIGH</td><td>5,028 (67.2%)</td><td>1,320 (17.8%)</td><td>1,090 (14.3%)</td></tr><tr><td>LOW</td><td>3,334 (46.4%)</td><td>2,902 (38.1%)</td><td>1,186 (15.5%)</td></tr><tr><td>MODERATE</td><td>1,787 (60.1%)</td><td>557 (18.9%)</td><td>618 (21.0%)</td></tr></tbody></table>

**Figure 7:** Correct and incorrect risk predictions for the five models. Extra weighting helps the models identify more MODERATE cases instead of labeling them LOW or HIGH.

The confusion matrices (Figure 7) show the trade-off made by dual weighting:



<table>
  <thead>
    <tr>
      <th>Risk Tier</th>
      <th>Precision</th>
      <th>Recall</th>
      <th>F1-Score</th>
      <th>Support</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>HIGH</td>
      <td>81.66%</td>
      <td>53.08%</td>
      <td>0.6434</td>
      <td>7,408</td>
    </tr>
    <tr>
      <td>LOW</td>
      <td>74.23%</td>
      <td>74.59%</td>
      <td>0.7441</td>
      <td>7,626</td>
    </tr>
    <tr>
      <td>MODERATE</td>
      <td>32.14%</td>
      <td>60.06%</td>
      <td>0.4187</td>
      <td>2,942</td>
    </tr>
    <tr>
      <td>Macro Average</td>
      <td>62.68%</td>
      <td>62.58%</td>
      <td>0.6021</td>
      <td>17,976</td>
    </tr>
    <tr>
      <td>Weighted Average</td>
      <td>70.39%</td>
      <td>63.35%</td>
      <td>0.6493</td>
      <td>17,976</td>
    </tr>
  </tbody>
</table>

19

- **Operational Trade-off:** HIGH recall shifts from 68.75% (5,093 caught of 7,408) to 53.08% (3,932 caught), while HIGH precision rises from 69.29% to 81.66%. Fewer HIGH items are flagged as HIGH, but approximately 82% of HIGH alerts are correct. Crucially, of the 3,476 actual HIGH items not flagged as HIGH, the majority (1,969 receipts, or 56.6%) are shifted into MODERATE warnings rather than being misclassified as safe LOW stock; meanwhile, severe false-safe errors (actual HIGH misclassified as LOW) dropped substantially from 2,186 to 1,507 receipts.

## **5.2 Demand Forecast Results**

We tested the demand models on 22,680 observations for each forecast day, covering 2017-07-17 to 2017-08-15. We compared them with a simple baseline that assumes sales will match the same day of the previous week. The models performed better on this test, as shown in Table 5 and Figure 8.

**Table 5:** Demand forecast errors compared with using sales from the same day of the previous week. Lower WAPE means a closer forecast.

<table>
  <thead>
    <tr>
      <th>Horizon</th>
      <th>Val WAPE</th>
      <th>Test MAE</th>
      <th>Test RMSE</th>
      <th>Test WAPE</th>
      <th>Naive MAE</th>
      <th>Naive WAPE</th>
      <th>Skill</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Day +1</td>
      <td>11.45%</td>
      <td>119.02</td>
      <td>290.01</td>
      <td>12.48%</td>
      <td>152.57</td>
      <td>16.00%</td>
      <td>+21.99%</td>
    </tr>
    <tr>
      <td>Day +2</td>
      <td>11.79%</td>
      <td>122.41</td>
      <td>295.74</td>
      <td>12.84%</td>
      <td>152.57</td>
      <td>16.00%</td>
      <td>+19.77%</td>
    </tr>
    <tr>
      <td>Day +3</td>
      <td>12.36%</td>
      <td>126.02</td>
      <td>305.57</td>
      <td>13.22%</td>
      <td>152.57</td>
      <td>16.00%</td>
      <td>+17.40%</td>
    </tr>
  </tbody>
</table>

20

<table><thead><tr><th>Horizon</th><th>LightGBM (Val)</th><th>LightGBM (Test)</th><th>7-Day Naive</th></tr></thead><tbody><tr><th>Day +1</th><td>11.4</td><td>12.5</td><td>16.0</td></tr><tr><th>Day +2</th><td>11.8</td><td>12.8</td><td>16.0</td></tr><tr><th>Day +3</th><td>12.4</td><td>13.2</td><td>16.0</td></tr></tbody></table>

### (b) Per-Family Forecast Skill (Horizon +1)

<table><thead><tr><th>Food group</th><th>Forecast Skill vs. 7-Day Seasonal Naive (%)</th></tr></thead><tbody><tr><th>GROCERY I</th><td>+37.5</td></tr><tr><th>BEVERAGES</th><td>+26.9</td></tr><tr><th>GROCERY II</th><td>+15.6</td></tr><tr><th>DELI</th><td>+15.3</td></tr><tr><th>BREAD/BAKERY</th><td>+9.4</td></tr><tr><th>DAIRY</th><td>+9.2</td></tr><tr><th>PREPARED FOODS</th><td>+6.2</td></tr><tr><th>PRODUCE</th><td>+3.0</td></tr><tr><th>FROZEN FOODS</th><td>-0.6</td></tr><tr><th>POULTRY</th><td>-1.3</td></tr><tr><th>SEAFOOD</th><td>-3.0</td></tr><tr><th>LIQUOR/WINE/BEER</th><td>-7.4</td></tr><tr><th>EGGS</th><td>-11.5</td></tr><tr><th>MEATS</th><td>-13.6</td></tr></tbody></table>

**Figure 8:** (a) Forecast error for each day ahead, compared with the validation data and the previous-week baseline. (b) One-day forecast results for each of the 14 food groups.

## **Main findings:**

- **Forecast error grows slightly with time:** Test error is about one percentage point higher than validation error. WAPE rises from 12.48% for tomorrow to 13.22% for three days ahead.

- **Results vary by food group:** The model does best for high-volume groups such as GROCERY I and BEVERAGES. It does less well for some groups with low or irregular sales, such as MEATS, EGGS, and SEAFOOD.

The historical demand data is not Malaysian and is divided among products using current stock share, which may overestimate slow-selling items. Forecasts therefore remain unvalidated advice, and automatic purchase orders stay disabled until at least two years of local product-level sales data are collected and checked.

## **5.3 Surplus Cargo Regression Model Evaluation**

When inventory batches are designated for donation or clearance rescue, Module 3 uses a machine-learning regression model to estimate surplus mass (Waste_Quantity in kilograms), supporting vehicle selection and cold-chain routing.

21

## **5.3.1 Benchmark Setup and Model Hyperparameters**

We benchmarked four regression algorithms on the cleaned food waste repository (8,000 total records), evaluated under an identical 80:20 train/test split (6,400 training samples and 1,600 held-out test samples, random seed 42) with standard feature scaling (StandardScaler) across all 20 engineered features (four numerical and 16 one-hot encoded categories):

1. **Linear Regression (Baseline):** Ordinary Least Squares (OLS) regression with intercept fitting.
2. **Decision Tree Regressor:** Standard CART regression tree optimized with squared error criterion (random_state=42).
3. **Random Forest Regressor:** Bagging ensemble of 100 regression trees with bootstrap sampling (n_estimators=100, random_state=42, parallelized with n_jobs=-1).
4. **XGBoost Regressor (Current Production Model):** Gradient boosted decision trees using the squared error objective, configured with n_estimators=150, learning_rate=0.08, max_depth=5, subsample=0.85, colsample_bytree=0.85, and random_state=42.

## **5.3.2 Regression Performance Comparison**

Table 6 details the comparative evaluation metrics on the 1,600 unseen test records, comprising the coefficient of determination ($R^2$), Mean Absolute Error (MAE), Root Mean Squared Error (RMSE), Mean Squared Error (MSE), and computational training runtime.

**Table 6:** Empirical evaluation of surplus cargo regression models on 1,600 held-out test records.

<table><thead><tr><th>Model Architecture</th><th>R² Score</th><th>MAE (kg)</th><th>RMSE (kg)</th><th>MSE</th><th>Train Time (s)</th></tr></thead><tbody><tr><td>Linear Regression (Baseline)</td><td>0.8005</td><td>4.238</td><td>7.807</td><td>60.952</td><td>0.0112</td></tr><tr><td>Decision Tree Regressor</td><td>0.9014</td><td>1.761</td><td>5.490</td><td>30.145</td><td>0.0363</td></tr><tr><td>Random Forest Regressor</td><td>0.9269</td><td>1.326</td><td>4.726</td><td>22.335</td><td>0.3011</td></tr><tr><td>XGBoost Regressor (Production)</td><td>0.9545</td><td>1.371</td><td>3.729</td><td>13.903</td><td>0.3728</td></tr></tbody></table>

### **Key Insights and Analysis:**

- **Cargo Mass Variance Explained ($R^2 = 95.45\%$):** The tuned XGBoost model captures 95.45% of the variance in surplus cargo weight, significantly outperforming the linear baseline ($R^2 = 80.05\%$) and single decision tree ($R^2 = 90.14\%$).

22

* **Robustness Against Large-Volume Tail Outliers:** While Random Forest records a marginal advantage in mean absolute deviation (MAE of 1.326 kg vs. 1.371 kg), XGBoost delivers a substantially lower RMSE (3.729 kg vs. 4.726 kg) and reduces MSE by 37.8% (13.903 vs. 22.335). In logistical operations, large prediction errors carry severe penalties (e.g., dispatching an undersized vehicle that cannot accommodate an evacuation batch). XGBoost’s gradient boosting specifically penalizes large residuals, reducing the risk of large errors that could cause an undersized vehicle assignment for bulk donations.

## **6 What the System Cannot Do Yet**

The system works as a proof of concept, but there are some important limitations. Table 7 explains what they are and what could be improved next.

23

**Table 7:** Current limits of the system and possible improvements.

<table><thead><tr><th colspan="3">Part of system</th></tr></thead><tbody><tr><td></td><th>Current limit</th><th>Possible next step</th></tr><tr><td>Demand forecast</td><td>The training data is from 2017 and comes from non-Malaysian stores. Splitting group-level forecasts by stock share may overestimate demand for slow-moving products. Some negative predictions are automatically set to zero.</td><td>Collect at least two years of Malaysian product-level sales data, then retrain and validate the model before enabling automatic purchase orders.</td></tr><tr><td>Malaysian public holidays</td><td>Malaysian public holidays are not modelled; demand forecasts do not account for Malaysian holiday effects or festive shopping spikes (e.g., Hari Raya, Chinese New Year, Deepavali).</td><td>Ingest historical multi-year Malaysian retail sales data matched with national and state holiday calendars to train localized festive calendar feature embeddings.</td></tr><tr><td>Spoilage model</td><td>The model was trained on historical food records from non-Malaysian stores. While cold-chain deviation and handling quality strongly correlate with spoilage in raw data, they are unrecorded at store receiving docks; the model relies on 19 observable intake features (stock pressure, shelf life, demand, calendar, category).</td><td>Equip receiving docks with rapid transit temperature loggers and retrain with Malaysian retail receiving records.</td></tr><tr><td>Intake DTE calibration</td><td>The 990 demonstration inventory lots were assigned synthetic remaining shelf-lives of 1–12 days relative to the anchor date (2026-10-30) to simulate active retail stock. In production, risk scores depend directly on actual physical expiry dates stamped at receiving docks.</td><td>Connect receiving dock barcode/RFID scanners directly to automate physical expiry date entry upon delivery.</td></tr><tr><td>Store rules</td><td>Discount tiers (15%, 25%, 50% fallback) are fixed percentages. Malaysian commodity prices from PriceCatcher are not yet used to dynamically adjust markdown depth based on competitor pricing.</td><td>Connect live PriceCatcher price data to dynamically adjust markdown depths, and expand surplus pathways to include animal feed and composting in alignment with ReFED destination frameworks [2].</td></tr><tr><td>End-to-end baseline comparison</td><td>The system lacks empirical comparative trials against an existing FIFO baseline in live operating retail stores; operational benefits are demonstrated through modular algorithmic benchmarks rather than live store-wide A/B testing.</td><td>Conduct field pilot studies across partner stores comparing FreshGuard’s FEFO-dynamic pricing workflow directly against standard FIFO operations.</td></tr><tr><td>Dashboard and sales log</td><td>Some totals in the dashboard are estimates, and the server and web app calculate them separately. Full-price and discounted sales are grouped under the same event label.</td><td>Calculate all totals in one place using recorded events, and tag each sale type separately.</td></tr><tr><td>Delivery planning</td><td>Each delivery is routed as a single trip from store to food bank. Multi-store pick-ups in the same area are not yet combined.</td><td>Add multi-stop routing (Vehicle Routing Problem) to combine pick-ups from several stores in the same area into one trip.</td></tr></tbody></table>

24

## 7 Conclusion

FreshGuard is a complete working system that connects cleaned inventory data, machine-learning models, food safety rules, delivery routing, and a web dashboard. The dual-weighted XGBoost spoilage model catches more of the hard-to-detect MODERATE-risk cases. The LightGBM demand forecasters consistently outperform a simple previous-week baseline. The cargo regression model estimates donation shipment weight ($R^2 = 95.45\%$), assisting fleet tier allocation.

Food safety is enforced at every step: expired stock is blocked from sale and donation and routed to bio-waste composting. Food that expires today or tomorrow is prioritized for food bank delivery, subject to a 30% donation cap that prevents stores from over-relying on charity. The web app’s adaptive action panel structures clearance workflows by clearly highlighting urgent actions at the top of the decision modal.

FreshGuard demonstrates a practical, end-to-end framework for surplus food management in urban retail environments, although demand forecasts remain advisory until retrained on local Malaysian retail sales data.

## References

[1] United Nations Environment Programme (UNEP), *Food Waste Index Report 2024: Think Eat Save — Tracking Global Food Waste to Halve It by 2030*, Nairobi, Kenya, 2024. Available: https://www.unep.org/resources/publication/food-waste-index-report-2024

[2] ReFED, *ReFED Food Waste Measurement Framework and Surplus Destination Taxonomy*, Technical Report, 2026. Available: https://refed.org/downloads/2026-refed-measurement-report.pdf

[3] T. Chen and C. Guestrin, “XGBoost: A Scalable Tree Boosting System,” in *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD ’16)*, San Francisco, CA, USA, pp. 785–794, 2016.

[4] G. Ke, Q. Meng, T. Finley, T. Wang, W. Chen, W. Ma, Q. Ye, and T.-Y. Liu, “LightGBM: A Highly Efficient Gradient Boosting Decision Tree,” in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 30, pp. 3146–3154, 2017.

25

[5] Department of Statistics Malaysia (OpenDOSM), *PriceCatcher Daily Retail Commodity Price Dataset*, Open Government Data Portal, CC BY 4.0. Available: https://open.dosm.gov.my/data-catalogue/pricecatcher

[6] Project OSRM, *Open Source Routing Machine — High-Performance Routing Engine for Shortest Paths in Road Networks*. Available: https://github.com/Project-OSRM

26