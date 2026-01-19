# Contoso Lab — Data Dictionary (v1)

## 1) Purpose
This project produces a CFO/CEO reporting pack from Contoso retail data.

Primary outputs (Week 1):
- KPI monthly trend
- Top stores/products
- Category mix and performance
- Data quality profile

Week 2:
- Load into Postgres (star schema)
- Regenerate the same reports from SQL
- Automated report pack generation

## 2) Source Data Overview

### Raw folder
`data/raw/contoso_2m/`

### Dimensions (lookup tables)
- `date.csv` — calendar dimension
- `product.csv` — product master + hierarchy
- `store.csv` — store/location attributes
- `customer.csv` — customer master (large)
- `currencyexchange.csv` — exchange rates (if used)

### Facts (transaction tables)
- `sales/*.csv` — denormalized sales line fact (includes OrderDate + ExchangeRate)
- `orders/*.csv` — order header fact
- `orderrows/*.csv` — order line fact

## 3) Canonical Reporting Grain (Week 1)
Primary reporting grain is: **Sales Line**  
Uniqueness key: `(OrderKey, LineNumber)`

## 4) Field Definitions (Week 1 Minimum Set)

### 4.1 Fact: Sales Line (from `sales/*.csv`)

| Field | Type | Example | Required | Description | Quality Rules | Used In KPIs |
|---|---:|---|---|---|---|---|
| OrderKey | int | 123456 | Yes | Order identifier | Not null; >0 | Orders, joins |
| LineNumber | int | 1 | Yes | Line number within order | Not null; >=1 | Uniqueness |
| OrderDate | date | 2019-07-15 | Yes | Date order placed | Must parse; within expected range | Trends, YoY/MoM |
| DeliveryDate | date | 2019-07-18 | No | Date delivered | Must parse if present; DeliveryDate >= OrderDate | Lead time |
| CustomerKey | int | 98765 | Yes | Customer dimension key | Not null | Customer mix, concentration |
| StoreKey | int | 12 | Yes | Store dimension key | Not null | Store/region KPIs |
| ProductKey | int | 501 | Yes | Product dimension key | Not null | Category/product KPIs |
| Quantity | int | 2 | Yes | Units sold on this line | >=0 (flag negatives) | Units, revenue, cost |
| UnitPrice | decimal | 100.00 | No | List price per unit | >=0 | Optional analysis |
| NetPrice | decimal | 90.00 | Yes | Net unit price (after discounts) | Can be 0; flag negatives | Revenue |
| UnitCost | decimal | 60.00 | Yes | Unit cost | >=0; flag negatives | COGS, GP |
| CurrencyCode | string | USD | Yes | Transaction currency | Non-empty; valid code list | FX exposure |
| ExchangeRate | decimal | 1.0000 | No* | Rate to reporting currency | If used: >0; missing handled | Revenue_base, GP_base |

\*ExchangeRate is required only if we do “base currency” reporting in Week 1.

### 4.2 Dimension: Product (from `product.csv`)
Join: `sales.ProductKey = product.ProductKey`

| Field | Type | Required | Description | Notes |
|---|---:|---|---|---|
| ProductKey | int | Yes | Primary key | join key |
| ProductName | string | Yes | Product display name | |
| Manufacturer | string | No | Manufacturer | |
| Brand | string | No | Brand | |
| Color | string | No | Color | |
| Cost | decimal | No | Master cost | NOT used for GP (we use UnitCost from fact) |
| Price | decimal | No | Master price | informational |
| CategoryKey / CategoryName | int/string | Yes | Category hierarchy | Category mix |
| SubCategoryKey / SubCategoryName | int/string | Yes | Subcategory hierarchy | Subcategory mix |

### 4.3 Dimension: Store (from `store.csv`)
Join: `sales.StoreKey = store.StoreKey`
(Store headers will define exact available location attributes.)

| Field | Type | Required | Description |
|---|---:|---|---|
| StoreKey | int | Yes | Primary key |
| StoreName | string | Usually | Display name |
| Country/Region/City | string | Optional | Geographic slicing |
| StoreType/Channel | string | Optional | Online vs physical, etc |

### 4.4 Dimension: Date (from `date.csv`)
Join: `sales.OrderDate (date) = date.Date`

| Field | Type | Required | Description |
|---|---:|---|---|
| Date | date | Yes | Date value |
| DateKey | int | Yes | Surrogate key (used in DB later) |
| Year, Quarter, Month | int | Yes | Calendar attributes |
| YearMonth / YearMonthNumber | string/int | Yes | Monthly grouping |
| DayOfWeek, WorkingDay | string/bool | No | Operational analysis |

## 5) Derived Measures (Metric Definitions)

All measures computed at Sales Line grain then aggregated.

| Measure | Formula |
|---|---|
| Revenue_Local | `NetPrice * Quantity` |
| COGS_Local | `UnitCost * Quantity` |
| GrossProfit_Local | `(NetPrice - UnitCost) * Quantity` |
| MarginPct_Local | `GrossProfit_Local / Revenue_Local` (guard if Revenue=0) |
| Revenue_Base | `Revenue_Local * ExchangeRate` (if ExchangeRate available/valid) |
| GP_Base | `GrossProfit_Local * ExchangeRate` |
| Orders | `COUNT(DISTINCT OrderK
