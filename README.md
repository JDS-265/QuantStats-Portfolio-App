# QuantStats Portfolio App

## 1. Purpose of the App

The **QuantStats Portfolio App** is an interactive Streamlit dashboard for analysing investment portfolios using historical market data.

The app allows the user to manually create:

- a main investment portfolio;
- a single benchmark ticker, such as `SPY` or `QQQ`;
- or a custom benchmark portfolio made of multiple assets.

The app is designed for educational portfolio analysis. It helps the user understand historical performance, risk, drawdowns, rolling metrics, portfolio optimisation, efficient frontier analysis, investment growth, Monte Carlo simulation and Excel reporting.

The app does **not** provide investment advice. It uses historical data and simplified statistical assumptions. Historical performance, optimised weights and simulated outcomes do not guarantee future results.

---

## 2. Main Capabilities

The app allows the user to:

1. create a custom portfolio using tickers and weights;
2. choose between manual weights and equal-weighted allocation;
3. compare the portfolio against a single benchmark ticker;
4. compare the portfolio against a custom benchmark portfolio;
5. download historical prices using `yfinance`;
6. calculate daily returns;
7. calculate historical performance metrics;
8. calculate risk and tail-risk metrics;
9. compare manual, equal-weighted and optimised portfolios;
10. calculate minimum volatility and maximum Sharpe portfolios;
11. analyse the efficient frontier;
12. simulate random portfolios;
13. compare strategy points against the efficient frontier;
14. analyse drawdowns;
15. analyse rolling volatility, rolling Sharpe, rolling beta and rolling correlation;
16. analyse return distributions;
17. calculate historical VaR and CVaR;
18. simulate historical investment growth;
19. create portfolio allocation pie charts;
20. run Monte Carlo simulations;
21. export a formatted Excel report.

---

## 3. Folder Structure

Recommended project structure:

```text
quantstats app/
│
├── Data/
├── .vscode/
│   └── launch.json
│
├── streamlit_quantstats_app.py
└── README.md
```

The core app file is:

```text
streamlit_quantstats_app.py
```

The README file should be saved as:

```text
README.md
```

---

## 4. Required Libraries

The app uses the following Python libraries:

```python
import io
import contextlib

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import quantstats as qs
import streamlit as st
import yfinance as yf
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from scipy.optimize import minimize
```

### 4.1 What each library does

| Library | Purpose in the app |
|---|---|
| `streamlit` | Creates the interactive dashboard interface |
| `pandas` | Handles tables, prices, returns, metrics and Excel outputs |
| `numpy` | Performs numerical calculations, simulations and matrix operations |
| `plotly.express` | Creates interactive charts such as histograms, scatter plots and pie charts |
| `plotly.graph_objects` | Creates more stable line charts and efficient frontier charts |
| `quantstats` | Calculates portfolio performance metrics such as CAGR, Sharpe, Sortino and drawdown |
| `yfinance` | Downloads historical market data from Yahoo Finance |
| `openpyxl` | Formats the exported Excel report |
| `scipy.optimize.minimize` | Performs portfolio optimisation |
| `io` | Creates the Excel file in memory for download |
| `contextlib` | Suppresses repeated `yfinance` terminal warnings during failed downloads |

---

## 5. Installation

If using Python 3.14, install the required libraries with:

```powershell
py -3.14 -m pip install streamlit pandas numpy plotly quantstats yfinance openpyxl scipy
```

If using Python 3.12, install them with:

```powershell
py -3.12 -m pip install streamlit pandas numpy plotly quantstats yfinance openpyxl scipy
```

---

## 6. How to Run the App

From inside the `quantstats app` folder, run:

```powershell
py -3.14 -m streamlit run .\streamlit_quantstats_app.py
```

Or, if using Python 3.12:

```powershell
py -3.12 -m streamlit run .\streamlit_quantstats_app.py
```

Avoid running only:

```powershell
streamlit run streamlit_quantstats_app.py
```

because that may use the wrong Python installation.

If the app was already running and you replaced the file, stop it first:

```powershell
Ctrl + C
```

Then restart:

```powershell
py -3.14 -m streamlit run .\streamlit_quantstats_app.py
```

If the browser still shows an older version, use:

```text
Ctrl + F5
```

---

## 7. Important Stability Correction

The app originally used `st.tabs()`.

In Streamlit, `st.tabs()` renders all tabs at the same time, even the tabs that are not currently open. Because this app contains many Plotly charts, Monte Carlo paths, rolling metrics, drawdowns and efficient frontier calculations, rendering every tab at once can overload the browser.

The corrected app uses a horizontal section selector:

```python
selected_section = st.radio(
    "Analysis section",
    analysis_sections,
    index=0,
    horizontal=True,
    label_visibility="collapsed"
)
```

This means only the selected page is rendered.

Purpose:

- make charts more stable;
- prevent charts from appearing and disappearing;
- reduce browser load;
- improve performance when many calculations are available;
- avoid overlapping Plotly elements.

---

## 8. Sidebar Structure

The sidebar is organised into eight sections.

### 8.1 Portfolio Setup

Controls the main portfolio identity and display settings.

Inputs:

- `Portfolio name`;
- `Portfolio construction method`;
- `Display currency symbol`;
- `Historical investment amount`.

Purpose:

- name the portfolio;
- choose between manual weights and equal-weighted construction;
- choose the visual currency symbol;
- define the amount used in the Investment Growth page.

Important note:

The currency symbol is visual only. It does not convert currencies.

---

### 8.2 Portfolio Tickers and Weights

Allows the user to manually create the main portfolio.

Default tickers:

```text
SPY
QQQ
```

The user can add or remove tickers manually.

Example:

```text
AAPL  0.30
MSFT  0.30
NVDA  0.20
SPY   0.20
```

The app automatically:

- removes empty rows;
- converts tickers to uppercase;
- removes zero or negative weights;
- combines duplicate tickers;
- normalises weights to 100%.

Purpose:

- make portfolio construction flexible;
- avoid predefined templates;
- allow the user to test any asset mix supported by Yahoo Finance.

---

### 8.3 Benchmark Setup

Defines the benchmark used for comparison.

Benchmark modes:

1. `Single benchmark ticker`;
2. `Custom benchmark portfolio`.

If using a single benchmark ticker, the default is:

```text
SPY
```

Purpose:

- compare the selected portfolio against a passive market reference;
- allow either a simple benchmark or a custom benchmark portfolio.

---

### 8.4 Benchmark Portfolio Tickers and Weights

Used only when the benchmark type is:

```text
Custom benchmark portfolio
```

Default tickers:

```text
SPY
QQQ
```

Purpose:

- create a benchmark made of multiple assets;
- compare the main portfolio against a more customised market reference.

Example:

```text
SPY  0.60
QQQ  0.40
```

---

### 8.5 Rolling Metrics

Controls the rolling window used in rolling calculations.

Default value:

```text
126 trading days
```

A 126-day rolling window is approximately six months of trading data.

Purpose:

- define the period used for rolling volatility;
- define the period used for rolling Sharpe;
- define the period used for rolling beta;
- define the period used for rolling correlation.

---

### 8.6 Optimization

Controls portfolio optimisation and efficient frontier settings.

Inputs:

- risk-free rate used for Max Sharpe;
- efficient frontier points;
- random portfolios for efficient frontier.

Default risk-free rate:

```text
0.00
```

The optimisation is long-only:

```text
minimum weight = 0%
maximum weight = 100%
total weights = 100%
```

Purpose:

- calculate minimum volatility portfolio;
- calculate maximum Sharpe portfolio;
- generate the efficient frontier;
- generate random portfolios for risk-return comparison.

Important note:

The optimisation is historical and in-sample. It uses the selected historical period to calculate expected returns and covariance.

---

### 8.7 Dates

Controls the historical data period.

Inputs:

- `Start date`;
- `End date`.

Purpose:

- define the sample period for prices;
- define the sample period for returns;
- affect all metrics, charts, optimisation, drawdowns, rolling metrics, investment growth and Monte Carlo assumptions.

Important note:

Changing the start date can materially change the results.

---

### 8.8 Monte Carlo

Controls simulation parameters.

Inputs:

- number of simulations;
- simulation horizon in trading days;
- Monte Carlo initial investment;
- random seed.

Purpose:

- simulate possible future paths using historical return statistics;
- estimate probability of loss;
- estimate simulated VaR and CVaR;
- estimate simulated drawdowns;
- make results reproducible using a random seed.

---

## 9. App Pages and What Each Page Is For

The app contains the following pages:

1. Executive Summary;
2. Portfolio Performance;
3. Optimized Portfolios;
4. Efficient Frontier;
5. Benchmark Comparison;
6. Drawdowns;
7. Rolling Metrics;
8. Distribution;
9. Tail Risk;
10. Investment Growth;
11. Monte Carlo;
12. Data & Export.

Each page has a specific analytical purpose.

---

## 10. Executive Summary

### Purpose

The Executive Summary gives a quick overview of the selected portfolio strategy compared with the benchmark.

It answers:

> How did my selected portfolio perform compared with the benchmark?

### Main outputs

- Total Return;
- CAGR;
- Sharpe Ratio;
- Max Drawdown;
- selected portfolio weights;
- benchmark portfolio weights, when applicable;
- full metrics table.

### Financial interpretation

This page is useful for a fast first read of the portfolio.

It shows whether the selected portfolio had:

- higher or lower total return than the benchmark;
- better or worse annualised return;
- better or worse risk-adjusted return;
- larger or smaller historical drawdown.

### Limitation

A good Executive Summary is not enough to judge a portfolio. The user should also check volatility, drawdowns, VaR, CVaR, rolling metrics and concentration.

---

## 11. Portfolio Performance

### Purpose

The Portfolio Performance page shows cumulative performance over time.

It answers:

> How did the portfolio grow through time compared with the benchmark and other strategies?

### Main outputs

- selected portfolio versus benchmark performance;
- all strategies versus benchmark performance;
- monthly returns table.

### Base 100 logic

The performance chart uses base 100 logic.

Example:

```text
100 → initial value
150 → value increased by 50%
80  → value fell by 20%
```

### Financial interpretation

This page helps the user see:

- which strategy compounded better;
- whether returns came smoothly or through volatile jumps;
- whether the benchmark outperformed during specific periods;
- how monthly returns changed through time.

### Important correction

The corrected app normalises performance so that the chart starts from base 100, making comparisons easier to interpret.

---

## 12. Optimized Portfolios

### Purpose

The Optimized Portfolios page compares different portfolio construction methods.

It answers:

> How do manual weights compare with simple and optimised allocations?

### Strategies compared

1. Manual Portfolio;
2. Equal Weighted Portfolio;
3. Minimum Volatility Portfolio;
4. Maximum Sharpe Portfolio.

### Manual Portfolio

Uses the weights entered by the user.

Purpose:

- reflect the user’s allocation idea;
- test a chosen portfolio structure;
- compare personal weighting against systematic alternatives.

### Equal Weighted Portfolio

Gives the same weight to every selected asset.

Purpose:

- create a simple neutral baseline;
- avoid subjective weighting;
- compare whether the manual portfolio adds value.

### Minimum Volatility Portfolio

Finds the historical long-only portfolio with the lowest expected volatility.

Purpose:

- reduce historical portfolio risk;
- find the least volatile combination of assets;
- test a defensive allocation.

### Maximum Sharpe Portfolio

Finds the historical long-only portfolio with the highest expected Sharpe Ratio.

Purpose:

- maximise expected return per unit of expected volatility;
- compare risk-adjusted allocation;
- identify the historically most efficient allocation.

### Main outputs

- strategy weights table;
- grouped bar chart of weights;
- expected return, expected volatility and expected Sharpe;
- historical risk-return scatter plot.

### Important limitation

The optimised portfolios are calculated using historical data from the same period used for analysis. This is an **in-sample optimisation**. It may overstate how good the optimised portfolio would be in a real future period.

---

## 13. Efficient Frontier

### Purpose

The Efficient Frontier page shows the expected risk-return universe for the selected portfolio assets.

It answers:

> For the assets selected, what combinations of return and risk are historically possible?

### Main outputs

- random portfolios;
- efficient frontier line;
- strategy points;
- table of strategy points;
- efficient frontier table;
- random portfolios table.

### What the chart shows

| Element | Meaning |
|---|---|
| Blue points | Random long-only portfolios generated from the selected assets |
| Orange line | Efficient frontier based on historical expected returns and covariance |
| Red diamonds | App strategies: Manual, Equal Weighted, Min Volatility and Max Sharpe |

### Financial interpretation

The efficient frontier shows the trade-off between expected annual return and expected annual volatility.

A portfolio is more attractive when it offers:

- higher expected return for the same volatility;
- lower volatility for the same expected return;
- better expected Sharpe Ratio.

### Important notes

If the portfolio has only two assets, the efficient frontier may look almost like a line. This is normal because with only two assets there are fewer possible portfolio combinations.

With four or more assets, the random portfolios usually form a wider cloud.

### Important limitation

The efficient frontier uses historical annualised expected returns and historical annualised covariance. It is not a forecast. Future returns, volatilities and correlations can differ significantly from the past.

---

## 14. Benchmark Comparison

### Purpose

The Benchmark Comparison page compares the selected portfolio directly against the benchmark.

It answers:

> Did the selected portfolio add value relative to the benchmark?

### Main outputs

- Total Return;
- CAGR;
- Annualized Volatility;
- Sharpe Ratio;
- Max Drawdown;
- VaR;
- CVaR;
- comparison bar chart.

### Financial interpretation

This page helps evaluate whether the portfolio performed better or worse than a passive reference.

A portfolio may have higher return than the benchmark but also higher risk. Therefore, the comparison should include:

- return;
- volatility;
- Sharpe Ratio;
- drawdown;
- tail risk.

### Benchmark types

The benchmark can be:

- a single ticker, such as `SPY` or `QQQ`;
- a custom benchmark portfolio with several tickers and weights.

---

## 15. Drawdowns

### Purpose

The Drawdowns page shows how much the portfolio fell from previous peaks.

It answers:

> How painful were the losses during the investment period?

### Main outputs

- selected portfolio versus benchmark drawdowns;
- all strategies drawdowns;
- drawdown summary table.

### Financial interpretation

A drawdown of `-20%` means the portfolio fell 20% from its previous high.

Drawdown is important because two portfolios can have similar returns but very different investor experiences.

A portfolio with smaller drawdowns is usually easier to hold psychologically.

### Important correction

The app uses more stable Plotly line charts and unique chart keys to avoid charts disappearing during rendering.

---

## 16. Rolling Metrics

### Purpose

The Rolling Metrics page shows how portfolio behaviour changes through time.

It answers:

> Was the portfolio’s risk and relationship with the benchmark stable over time?

### Metrics calculated

- Rolling Volatility;
- Rolling Sharpe Ratio;
- Rolling Beta;
- Rolling Correlation.

### Rolling Volatility

Measures annualised volatility over a moving window.

Purpose:

- identify high-risk and low-risk periods;
- detect volatility regimes;
- compare risk through time.

### Rolling Sharpe Ratio

Measures risk-adjusted return over a moving window.

Purpose:

- check whether risk-adjusted performance improved or deteriorated;
- identify unstable strategy performance.

### Rolling Beta

Measures sensitivity to the benchmark.

General interpretation:

```text
Beta > 1  → portfolio tends to move more than the benchmark
Beta = 1  → portfolio moves similarly to the benchmark
Beta < 1  → portfolio tends to move less than the benchmark
Beta < 0  → portfolio tends to move opposite to the benchmark
```

### Rolling Correlation

Measures co-movement between portfolio and benchmark.

General interpretation:

```text
Correlation close to 1   → strong positive relationship
Correlation close to 0   → weak relationship
Correlation close to -1  → strong negative relationship
```

---

## 17. Distribution

### Purpose

The Distribution page analyses the daily return distribution.

It answers:

> What does the distribution of daily returns look like?

### Main outputs

- histogram of daily returns;
- boxplot of daily returns.

### Histogram

Shows how often returns fall into different ranges.

Purpose:

- identify whether daily returns are concentrated around zero;
- detect extreme positive or negative days;
- inspect tail behaviour visually.

### Boxplot

Shows median, interquartile range and outliers.

Purpose:

- compare dispersion between strategies;
- identify outliers;
- understand volatility and extreme values.

---

## 18. Tail Risk

### Purpose

The Tail Risk page focuses on extreme losses.

It answers:

> What happens in the worst historical daily returns?

### Main outputs

- Historical VaR 95%;
- Historical CVaR 95%;
- Worst Daily Return;
- Skewness;
- Excess Kurtosis;
- VaR/CVaR bar chart.

### Historical VaR 95%

VaR means Value at Risk.

Historical VaR 95% estimates the daily return threshold exceeded by the worst 5% of observations.

Example:

```text
VaR 95% = -2.5%
```

Interpretation:

```text
Historically, 5% of daily returns were worse than -2.5%.
```

Limitation:

VaR does not show how severe losses are beyond the threshold.

### Historical CVaR 95%

CVaR means Conditional Value at Risk.

It measures the average return of the worst 5% of historical days.

Example:

```text
CVaR 95% = -4.0%
```

Interpretation:

```text
In the worst 5% of historical days, the average loss was 4.0%.
```

CVaR is usually more informative than VaR because it measures the severity of tail losses.

### Skewness

Measures asymmetry in returns.

```text
Positive skewness → more extreme positive returns
Negative skewness → more extreme negative returns
Near zero         → more symmetric distribution
```

### Excess Kurtosis

Measures how fat the tails are compared with a normal distribution.

High excess kurtosis suggests more extreme observations.

---

## 19. Investment Growth

### Purpose

The Investment Growth page translates returns into money terms.

It answers:

> If I invested X at the start date, how much would it be worth today?

### Main outputs

- initial investment;
- selected portfolio final value;
- benchmark final value;
- gain or loss;
- total return;
- investment growth chart;
- investment summary table;
- portfolio allocation pie chart.

### Formula

```text
Investment value = Initial investment × cumulative return index
```

### Financial interpretation

This page is useful because percentages can be abstract. Converting returns into money values makes the result easier to interpret.

Example:

```text
Initial investment = $10,000
Final value = $15,500
Gain/Loss = $5,500
```

### Limitation

The calculation assumes a simplified historical investment path. It does not include:

- taxes;
- transaction costs;
- currency conversion;
- inflation;
- slippage;
- real-life rebalancing costs.

---

## 20. Monte Carlo

### Purpose

The Monte Carlo page simulates possible future portfolio paths based on historical statistics.

It answers:

> What possible future outcomes could occur under simplified statistical assumptions?

### Model used

The simulation uses:

- historical mean daily returns;
- historical covariance matrix;
- selected portfolio weights;
- multivariate normal return simulation.

### Main outputs

- sample simulated paths;
- percentile paths;
- distribution of final values;
- Monte Carlo summary table;
- probability of loss;
- simulated VaR;
- simulated CVaR;
- simulated max drawdown.

### Financial interpretation

Monte Carlo helps visualise uncertainty. It does not predict the future exactly.

The simulation can show:

- optimistic scenarios;
- median scenarios;
- pessimistic scenarios;
- probability of ending below the initial investment;
- possible drawdown paths.

### Important limitation

The model assumes that future returns behave statistically like the historical sample. It also assumes multivariate normality, which can underestimate extreme market events because real markets often have fat tails, jumps and regime changes.

---

## 21. Data & Export

### Purpose

The Data & Export page allows the user to inspect recent data and download the Excel report.

It answers:

> What data was used, and how can I export the analysis?

### Main outputs

- recent price data;
- recent strategy returns;
- formatted Excel report download button.

### Excel report

The exported Excel includes:

1. `Assumptions`;
2. `Strategy Weights`;
3. `Optimization Summary`;
4. `Efficient Frontier`;
5. `Random Portfolios`;
6. `Frontier Strategy Points`;
7. `Prices`;
8. `Asset Returns`;
9. `Benchmark Returns`;
10. `Strategy Returns`;
11. `Strategy Benchmark`;
12. `Performance Base 100`;
13. `Investment Growth`;
14. `Investment Summary`;
15. `Drawdowns`;
16. `Monthly Returns`;
17. `Metrics`;
18. `Rolling Volatility`;
19. `Rolling Sharpe`;
20. `Monte Carlo Summary`.

### Excel formatting

The Excel export is formatted with:

- bold headers;
- filters;
- frozen first row;
- adjusted column widths;
- percentage formatting;
- currency formatting.

---

## 22. Data Download Logic

The app downloads data from Yahoo Finance using `yfinance`.

The corrected version includes robust download logic:

1. it first tries to download all tickers in one batch;
2. if the batch download fails or returns incomplete data, it downloads tickers individually;
3. it suppresses repeated `yfinance` terminal messages such as `Failed downloads`;
4. it extracts `Close` or `Adj Close` prices from different `yfinance` output formats;
5. it removes missing tickers and warns the user inside the app;
6. it continues with valid tickers where possible.

### Why this was needed

Yahoo Finance and `yfinance` can sometimes return errors such as:

```text
Failed downloads: TypeError("'NoneType' object is not subscriptable")
```

This can happen while the user is editing tickers or when Yahoo temporarily fails.

The app now handles this more gracefully.

---

## 23. Main Code Blocks

This README explains the logic of the app. The full implementation is inside:

```text
streamlit_quantstats_app.py
```

### 23.1 Data cleaning functions

Key functions:

- `clean_weights_table()`;
- `normalize_weights()`;
- `make_streamlit_safe_dataframe()`.

Purpose:

- clean user input;
- remove invalid tickers and weights;
- convert mixed data types for Streamlit display;
- normalise weights to 100%.

---

### 23.2 Price download functions

Key functions:

- `_silent_yfinance_download()`;
- `_extract_close_prices()`;
- `_download_single_ticker_price()`;
- `download_prices()`.

Purpose:

- download prices from Yahoo Finance;
- reduce repeated terminal errors;
- handle single and multiple tickers;
- fallback to individual ticker downloads;
- return a clean price table.

---

### 23.3 Return calculation functions

Key functions:

- `calculate_returns()`;
- `calculate_portfolio_returns()`.

Purpose:

- convert prices into daily returns;
- calculate weighted portfolio returns.

Formula:

```text
Daily return = Price today / Price yesterday - 1
Portfolio return = sum(asset return × asset weight)
```

---

### 23.4 Risk and performance functions

Key functions:

- `calculate_metric_table()`;
- `historical_var()`;
- `historical_cvar()`;
- `calculate_drawdowns()`;
- `calculate_monthly_returns()`.

Purpose:

- calculate performance metrics;
- calculate downside risk;
- calculate monthly returns;
- calculate drawdown series.

---

### 23.5 Optimisation functions

Key functions:

- `optimize_min_volatility()`;
- `optimize_max_sharpe()`;
- `create_strategy_weights()`;
- `create_strategy_returns()`;
- `create_optimization_summary()`.

Purpose:

- create manual, equal-weighted, minimum volatility and maximum Sharpe portfolios;
- calculate expected risk-return metrics;
- compare different portfolio construction methods.

---

### 23.6 Efficient frontier functions

Key functions:

- `create_random_portfolios()`;
- `create_efficient_frontier()`;
- `create_frontier_strategy_points()`;
- `create_efficient_frontier_figure()`.

Purpose:

- generate random portfolios;
- calculate the efficient frontier;
- place the app strategies on the frontier chart;
- show expected return, volatility and Sharpe trade-offs.

---

### 23.7 Rolling metrics functions

Key function:

- `calculate_rolling_metrics()`.

Purpose:

- calculate rolling volatility;
- calculate rolling Sharpe;
- calculate rolling beta;
- calculate rolling correlation.

---

### 23.8 Stable chart functions

Key function:

- `create_stable_line_figure()`.

Purpose:

- create more stable Plotly line charts;
- avoid charts disappearing;
- reduce rendering problems;
- improve readability.

---

### 23.9 Monte Carlo functions

Key functions:

- `simulate_monte_carlo()`;
- `create_monte_carlo_summary()`.

Purpose:

- simulate possible future portfolio paths;
- calculate simulated final values;
- calculate simulated probability of loss;
- calculate simulated VaR, CVaR and max drawdown.

---

### 23.10 Investment growth functions

Key function:

- `create_investment_growth_summary()`.

Purpose:

- calculate final value of a historical investment;
- calculate gain/loss;
- calculate total return in money terms.

---

### 23.11 Excel export functions

Key functions:

- `create_excel_export()`;
- `format_workbook()`.

Purpose:

- create a downloadable Excel report;
- format sheets;
- apply percentages and currency formats;
- make outputs easier to audit outside Streamlit.

---

## 24. Metrics Summary Table

| Metric | What it measures | Purpose |
|---|---|---|
| Total Return | Total compounded return over the selected period | Measures full-period performance |
| CAGR | Annualised compounded return | Makes different periods comparable |
| Annualized Volatility | Annualised standard deviation of returns | Measures risk/fluctuation |
| Sharpe Ratio | Return per unit of volatility | Measures risk-adjusted return |
| Sortino Ratio | Return per unit of downside volatility | Measures downside-adjusted return |
| Max Drawdown | Worst peak-to-trough loss | Measures worst historical decline |
| Best Daily Return | Highest one-day return | Shows best short-term gain |
| Worst Daily Return | Lowest one-day return | Shows worst short-term loss |
| Historical VaR 95% | 5th percentile historical daily return | Measures loss threshold |
| Historical CVaR 95% | Average of worst 5% daily returns | Measures tail-loss severity |
| Skewness | Asymmetry of returns | Shows upside/downside bias |
| Excess Kurtosis | Tail heaviness | Shows frequency of extreme observations |
| Rolling Volatility | Moving-window risk | Shows changing risk over time |
| Rolling Sharpe | Moving-window risk-adjusted return | Shows changing performance quality |
| Rolling Beta | Sensitivity to benchmark | Measures benchmark exposure |
| Rolling Correlation | Relationship with benchmark | Measures co-movement |
| Probability of Loss | Share of simulations ending negative | Measures simulated downside frequency |
| Simulated VaR | Downside percentile in simulations | Measures simulated loss threshold |
| Simulated CVaR | Average worst simulated outcomes | Measures simulated tail severity |
| Expected Return | Annualised historical mean return | Input for optimisation and frontier |
| Expected Volatility | Annualised historical covariance-based volatility | Risk input for optimisation and frontier |
| Expected Sharpe | Expected return divided by expected volatility | Risk-return efficiency metric |

---

## 25. Recommended Workflow

A practical workflow is:

1. enter the portfolio name;
2. enter tickers and weights;
3. choose manual or equal-weighted construction;
4. choose the benchmark;
5. select the start and end date;
6. review Executive Summary;
7. review Portfolio Performance;
8. compare Optimized Portfolios;
9. check Efficient Frontier;
10. compare against the benchmark;
11. analyse Drawdowns;
12. review Rolling Metrics;
13. inspect Distribution and Tail Risk;
14. check Investment Growth;
15. run Monte Carlo;
16. export the Excel report.

---

## 26. Recommendations for Using the App

### 26.1 Use a meaningful benchmark

A portfolio should be compared against a relevant benchmark.

Examples:

- US equity portfolio → `SPY`;
- Nasdaq/technology portfolio → `QQQ`;
- custom strategy → custom benchmark portfolio.

---

### 26.2 Compare manual and equal-weighted portfolios

Always compare manual weights against equal weighting.

If the manual portfolio performs worse than equal weighting, the weighting logic should be reviewed.

---

### 26.3 Watch concentration

Use the allocation table, pie chart and optimisation weights to check concentration.

A portfolio dominated by one asset can have higher specific risk.

---

### 26.4 Do not trust optimisation blindly

Optimised portfolios can look strong historically but may be overfitted.

Always check:

- largest asset weight;
- drawdown;
- CVaR;
- rolling Sharpe;
- benchmark comparison;
- efficient frontier position.

---

### 26.5 Use drawdown with return

High return is not enough.

A portfolio should be analysed with:

- return;
- volatility;
- drawdown;
- Sharpe;
- CVaR;
- concentration.

---

### 26.6 Use Monte Carlo as scenario analysis

Monte Carlo is not a prediction.

Use it to understand possible scenarios, not to forecast exact future returns.

---

### 26.7 Export Excel for review

Use the Excel export to review:

- assumptions;
- weights;
- returns;
- metrics;
- efficient frontier;
- investment growth;
- Monte Carlo summary.

This makes the analysis easier to audit.

---

## 27. Data Quality Notes

The app depends on Yahoo Finance data through `yfinance`.

Possible data issues include:

- missing prices;
- adjusted price inconsistencies;
- invalid tickers;
- ticker changes;
- delisted assets;
- temporary Yahoo Finance API errors;
- different trading calendars;
- incomplete historical data.

If the app returns empty data or unusual results, check:

1. whether the ticker is valid;
2. whether Yahoo Finance has data for that ticker;
3. whether the selected date range is valid;
4. whether the ticker has enough historical observations;
5. whether Yahoo Finance is temporarily unstable.

---

## 28. Important Limitations

This app has important limitations:

1. it uses historical data;
2. it depends on Yahoo Finance data through `yfinance`;
3. it does not predict future returns;
4. it does not provide investment advice;
5. it does not include transaction costs;
6. it does not include taxes;
7. it does not include inflation;
8. it does not perform currency conversion;
9. it does not include slippage;
10. it does not include liquidity constraints;
11. it does not include fundamental analysis;
12. it does not include valuation analysis;
13. it assumes simplified fixed weights unless manually changed;
14. it does not model periodic rebalancing costs;
15. optimisation can suffer from overfitting;
16. optimisation is in-sample;
17. efficient frontier results depend strongly on historical expected returns and covariance;
18. Monte Carlo assumes multivariate normal returns;
19. real market events can be more extreme than simulated scenarios;
20. future correlations can differ from historical correlations.

---

## 29. In-Sample Optimisation Warning

The optimised portfolios are calculated using the same historical period used for performance analysis.

This means:

```text
The app optimises using the past and then evaluates performance on that same past.
```

This is useful for learning, but it can create overfitting.

A portfolio that looks excellent historically may perform worse out-of-sample.

For a more realistic analysis, future improvements could include:

- train/test split;
- walk-forward optimisation;
- rolling optimisation;
- transaction cost modelling;
- rebalancing rules.

---

## 30. Fixed Weight and Rebalancing Assumption

The app uses simplified portfolio weights.

In practice, portfolio weights drift through time as asset prices move.

The app does not currently model:

- monthly rebalancing;
- quarterly rebalancing;
- annual rebalancing;
- transaction costs from rebalancing;
- tax impact from rebalancing;
- bid/ask spreads.

Therefore, the historical portfolio return is a simplified approximation.

---

## 31. Streamlit Maintenance Notes

When editing or extending the app, use the modern Streamlit width syntax:

```python
st.plotly_chart(fig, width="stretch")
st.dataframe(df, width="stretch")
```

Avoid using:

```python
use_container_width=True
```

because this syntax is deprecated in newer Streamlit versions.

Also, each Plotly chart should have a unique key where possible:

```python
st.plotly_chart(fig, width="stretch", key="unique_chart_key")
```

Purpose:

- reduce chart rendering conflicts;
- improve Streamlit stability;
- avoid charts disappearing or being overwritten.

---

## 32. Troubleshooting

### 32.1 `ModuleNotFoundError: No module named 'quantstats'`

Cause:

The app is running with a Python version where `quantstats` is not installed.

Fix:

```powershell
py -3.14 -m pip install quantstats
py -3.14 -m streamlit run .\streamlit_quantstats_app.py
```

---

### 32.2 `Failed downloads` from `yfinance`

Example:

```text
Failed downloads: TypeError("'NoneType' object is not subscriptable")
```

Cause:

Yahoo Finance or `yfinance` temporarily failed, often while tickers are being edited.

Fix:

- check ticker spelling;
- click `Refresh data`;
- wait a few seconds and rerun;
- reduce the number of tickers temporarily;
- check whether Yahoo Finance has historical data for that ticker.

The corrected app includes fallback logic to reduce this issue.

---

### 32.3 Charts appear and disappear

Cause:

Too many charts being rendered at once or browser memory pressure.

Fix implemented:

- the app uses a horizontal page selector instead of `st.tabs()`;
- only one analysis page is rendered at a time;
- key line charts use `plotly.graph_objects` for better stability;
- Plotly charts use unique keys.

Additional user action:

```text
Ctrl + F5
```

And restart Streamlit:

```powershell
Ctrl + C
py -3.14 -m streamlit run .\streamlit_quantstats_app.py
```

---

### 32.4 Efficient Frontier looks like a line

Cause:

The portfolio has only one or two assets.

With two assets, the efficient frontier naturally looks much more linear.

Fix:

Use more assets if you want a wider random portfolio cloud.

Example:

```text
AAPL  0.25
MSFT  0.25
NVDA  0.20
SPY   0.15
QQQ   0.15
```

---

### 32.5 Not enough return observations

Cause:

The selected date range is too short or some tickers do not have enough historical data.

Fix:

- choose an earlier start date;
- remove tickers with limited history;
- check if the ticker is newly listed.

---

## 33. Future Improvements

Possible future improvements include:

1. portfolio rebalancing frequency;
2. transaction costs;
3. tax assumptions;
4. inflation-adjusted returns;
5. real currency conversion;
6. factor exposure analysis;
7. rolling portfolio optimisation;
8. out-of-sample backtesting;
9. train/test split for optimisation;
10. benchmark tracking error;
11. information ratio;
12. downside beta;
13. live data source alternatives;
14. PDF report export;
15. risk-free rate from live Treasury/FRED data;
16. dividend income analysis;
17. portfolio contribution to return;
18. portfolio contribution to volatility;
19. VaR by asset contribution;
20. Streamlit cloud deployment.

---

## 34. Version Notes

This corrected version includes the following improvements:

1. Efficient Frontier page added;
2. random portfolios added;
3. strategy points added to the frontier chart;
4. efficient frontier export added to Excel;
5. random portfolio export added to Excel;
6. frontier strategy points export added to Excel;
7. stable page navigation added;
8. `st.tabs()` replaced by horizontal page selector;
9. line charts made more stable with `plotly.graph_objects`;
10. unique chart keys added;
11. yfinance download fallback added;
12. repeated yfinance terminal errors suppressed;
13. performance base 100 normalisation corrected;
14. chart readability improved;
15. Streamlit width syntax kept as `width="stretch"`.

---

## 35. Conclusion

The QuantStats Portfolio App converts a Python portfolio analysis workflow into an interactive dashboard.

It allows the user to manually build portfolios, compare them with benchmarks, analyse historical performance, evaluate risk, test optimised allocations, inspect the efficient frontier, simulate investment growth, run Monte Carlo scenarios and export a structured Excel report.

The app is suitable for:

- learning portfolio analytics;
- practising Python for Finance;
- comparing portfolio strategies;
- understanding risk-return trade-offs;
- building stronger dashboard skills in Streamlit.

It should always be used with caution because historical performance, optimisation, efficient frontier analysis and Monte Carlo simulations do not guarantee future results.

