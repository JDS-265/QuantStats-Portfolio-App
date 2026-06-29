import io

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


# ============================================================
# QUANTSTATS PORTFOLIO APP
# CLEAN VERSION
# USER CREATES PORTFOLIOS MANUALLY
# DEFAULT TICKERS ONLY: SPY AND QQQ
# ============================================================

st.set_page_config(
    page_title="QuantStats Portfolio App",
    page_icon="📊",
    layout="wide"
)


# ============================================================
# DEFAULT TABLES
# ============================================================

DEFAULT_PORTFOLIO = pd.DataFrame({
    "Ticker": ["SPY", "QQQ"],
    "Weight": [0.50, 0.50]
})

DEFAULT_BENCHMARK_PORTFOLIO = pd.DataFrame({
    "Ticker": ["SPY", "QQQ"],
    "Weight": [0.50, 0.50]
})


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def make_streamlit_safe_dataframe(df):
    if df is None or df.empty:
        return pd.DataFrame()

    output = df.copy()

    for column in output.columns:
        if output[column].dtype == "object":
            output[column] = output[column].astype(str)

    return output


def normalize_weights(weights):
    weights = pd.Series(weights, dtype=float)
    weights = weights[weights > 0]

    total_weight = weights.sum()

    if total_weight == 0:
        raise ValueError("The sum of weights cannot be zero.")

    return weights / total_weight


def clean_weights_table(weights_df):
    output = weights_df.copy()

    output = output.dropna(subset=["Ticker", "Weight"])
    output["Ticker"] = output["Ticker"].astype(str).str.upper().str.strip()
    output["Weight"] = pd.to_numeric(output["Weight"], errors="coerce")
    output = output.dropna(subset=["Weight"])
    output = output[output["Ticker"] != ""]
    output = output[output["Weight"] > 0]

    if output.empty:
        return pd.Series(dtype=float)

    weights = pd.Series(
        data=output["Weight"].values,
        index=output["Ticker"].values,
        dtype=float
    )

    weights = weights.groupby(level=0).sum()
    weights = normalize_weights(weights)

    return weights


def format_currency(value, currency_symbol="$"):
    if pd.isna(value):
        return "N/A"

    return f"{currency_symbol}{value:,.2f}"


def safe_file_name(name):
    safe_name = name.lower().strip()
    safe_name = safe_name.replace(" ", "_")
    safe_name = safe_name.replace("/", "_")
    safe_name = safe_name.replace("\\", "_")
    safe_name = safe_name.replace(":", "_")
    safe_name = safe_name.replace("*", "_")
    safe_name = safe_name.replace("?", "_")

    return safe_name


@st.cache_data(ttl=3600)
def download_prices(tickers, start_date, end_date):
    tickers = list(dict.fromkeys([ticker.upper().strip() for ticker in tickers if ticker]))

    if len(tickers) == 0:
        return pd.DataFrame()

    raw_data = yf.download(
        tickers=tickers,
        start=start_date,
        end=end_date,
        auto_adjust=True,
        progress=False
    )

    if raw_data.empty:
        return pd.DataFrame()

    if isinstance(raw_data.columns, pd.MultiIndex):
        if "Close" not in raw_data.columns.get_level_values(0):
            return pd.DataFrame()

        prices = raw_data["Close"].copy()

    else:
        if "Close" not in raw_data.columns:
            return pd.DataFrame()

        prices = raw_data["Close"].copy()

        if isinstance(prices, pd.Series):
            prices = prices.to_frame(name=tickers[0])

    prices = prices.dropna(how="all")

    if prices.index.tz is not None:
        prices.index = prices.index.tz_localize(None)

    available_columns = [ticker for ticker in tickers if ticker in prices.columns]

    if len(available_columns) == 0:
        return pd.DataFrame()

    prices = prices[available_columns].dropna()

    return prices


def calculate_returns(prices):
    return prices.pct_change().dropna()


def calculate_portfolio_returns(asset_returns, weights):
    return asset_returns.multiply(weights, axis=1).sum(axis=1)


def calculate_drawdowns(returns_df):
    cumulative = (1 + returns_df).cumprod()
    running_peak = cumulative.cummax()
    drawdowns = cumulative / running_peak - 1

    return drawdowns


def historical_var(series, confidence_level=0.95):
    clean_series = pd.Series(series).dropna()

    if clean_series.empty:
        return np.nan

    return clean_series.quantile(1 - confidence_level)


def historical_cvar(series, confidence_level=0.95):
    clean_series = pd.Series(series).dropna()

    if clean_series.empty:
        return np.nan

    var_value = historical_var(clean_series, confidence_level)

    return clean_series[clean_series <= var_value].mean()


def safe_quantstats_metric(function, series, **kwargs):
    try:
        return function(series, **kwargs)
    except Exception:
        return np.nan


def calculate_metric_table(returns_df, periods_per_year=252):
    rows = []

    for column in returns_df.columns:
        series = returns_df[column].dropna()

        if series.empty:
            continue

        rows.append({
            "Series": column,
            "Observations": len(series),
            "Total Return": safe_quantstats_metric(qs.stats.comp, series),
            "CAGR": safe_quantstats_metric(qs.stats.cagr, series),
            "Annualized Volatility": safe_quantstats_metric(qs.stats.volatility, series, periods=periods_per_year),
            "Sharpe Ratio": safe_quantstats_metric(qs.stats.sharpe, series, periods=periods_per_year),
            "Sortino Ratio": safe_quantstats_metric(qs.stats.sortino, series, periods=periods_per_year),
            "Max Drawdown": safe_quantstats_metric(qs.stats.max_drawdown, series),
            "Best Daily Return": series.max(),
            "Worst Daily Return": series.min(),
            "Historical VaR 95%": historical_var(series, 0.95),
            "Historical CVaR 95%": historical_cvar(series, 0.95),
            "Skewness": series.skew(),
            "Excess Kurtosis": series.kurt()
        })

    return pd.DataFrame(rows)


def calculate_monthly_returns(daily_returns):
    return (1 + daily_returns).resample("ME").prod() - 1


def calculate_rolling_metrics(portfolio_returns, benchmark_returns, rolling_window=126):
    combined = pd.concat([portfolio_returns, benchmark_returns], axis=1).dropna()
    combined.columns = ["Portfolio", "Benchmark"]

    rolling_volatility = combined.rolling(rolling_window).std() * np.sqrt(252)

    rolling_sharpe = (
        combined.rolling(rolling_window).mean()
        / combined.rolling(rolling_window).std()
    ) * np.sqrt(252)

    rolling_sharpe = rolling_sharpe.replace([np.inf, -np.inf], np.nan)

    rolling_beta = (
        combined["Portfolio"].rolling(rolling_window).cov(combined["Benchmark"])
        / combined["Benchmark"].rolling(rolling_window).var()
    )

    rolling_correlation = combined["Portfolio"].rolling(rolling_window).corr(combined["Benchmark"])

    return rolling_volatility, rolling_sharpe, rolling_beta, rolling_correlation


# ============================================================
# OPTIMIZATION FUNCTIONS
# ============================================================

def portfolio_expected_return(weights, expected_returns):
    return np.dot(weights, expected_returns)


def portfolio_volatility(weights, covariance_matrix):
    return np.sqrt(weights @ covariance_matrix @ weights)


def portfolio_sharpe(weights, expected_returns, covariance_matrix, risk_free_rate=0):
    port_return = portfolio_expected_return(weights, expected_returns)
    port_volatility = portfolio_volatility(weights, covariance_matrix)

    if port_volatility == 0:
        return np.nan

    return (port_return - risk_free_rate) / port_volatility


def negative_sharpe(weights, expected_returns, covariance_matrix, risk_free_rate=0):
    return -portfolio_sharpe(weights, expected_returns, covariance_matrix, risk_free_rate)


def volatility_objective(weights, covariance_matrix):
    return portfolio_volatility(weights, covariance_matrix)


def optimize_max_sharpe(expected_returns, covariance_matrix, risk_free_rate=0):
    number_of_assets = len(expected_returns)

    if number_of_assets == 1:
        return pd.Series([1.0])

    initial_guess = np.repeat(1 / number_of_assets, number_of_assets)
    bounds = tuple((0, 1) for _ in range(number_of_assets))

    constraints = (
        {
            "type": "eq",
            "fun": lambda weights: np.sum(weights) - 1
        },
    )

    try:
        result = minimize(
            negative_sharpe,
            initial_guess,
            args=(expected_returns, covariance_matrix, risk_free_rate),
            method="SLSQP",
            bounds=bounds,
            constraints=constraints
        )

        if not result.success:
            return pd.Series(initial_guess)

        return pd.Series(result.x)

    except Exception:
        return pd.Series(initial_guess)


def optimize_min_volatility(covariance_matrix):
    number_of_assets = covariance_matrix.shape[0]

    if number_of_assets == 1:
        return pd.Series([1.0])

    initial_guess = np.repeat(1 / number_of_assets, number_of_assets)
    bounds = tuple((0, 1) for _ in range(number_of_assets))

    constraints = (
        {
            "type": "eq",
            "fun": lambda weights: np.sum(weights) - 1
        },
    )

    try:
        result = minimize(
            volatility_objective,
            initial_guess,
            args=(covariance_matrix,),
            method="SLSQP",
            bounds=bounds,
            constraints=constraints
        )

        if not result.success:
            return pd.Series(initial_guess)

        return pd.Series(result.x)

    except Exception:
        return pd.Series(initial_guess)


def create_strategy_weights(asset_returns, manual_weights, portfolio_name, risk_free_rate=0):
    asset_names = asset_returns.columns.tolist()
    number_of_assets = len(asset_names)

    expected_returns = asset_returns.mean() * 252
    covariance_matrix = asset_returns.cov() * 252

    equal_weights = pd.Series(
        np.repeat(1 / number_of_assets, number_of_assets),
        index=asset_names
    )

    min_vol_weights = optimize_min_volatility(
        covariance_matrix=covariance_matrix.values
    )
    min_vol_weights.index = asset_names

    max_sharpe_weights = optimize_max_sharpe(
        expected_returns=expected_returns.values,
        covariance_matrix=covariance_matrix.values,
        risk_free_rate=risk_free_rate
    )
    max_sharpe_weights.index = asset_names

    strategy_weights = {
        f"{portfolio_name} - Manual": manual_weights,
        f"{portfolio_name} - Equal Weighted": equal_weights,
        f"{portfolio_name} - Min Volatility": min_vol_weights,
        f"{portfolio_name} - Max Sharpe": max_sharpe_weights
    }

    return strategy_weights, expected_returns, covariance_matrix


def create_strategy_returns(asset_returns, strategy_weights):
    strategy_returns = pd.DataFrame(index=asset_returns.index)

    for strategy_name, weights in strategy_weights.items():
        strategy_returns[strategy_name] = calculate_portfolio_returns(asset_returns, weights)

    return strategy_returns


def create_weights_table(strategy_weights):
    rows = []

    for strategy_name, weights in strategy_weights.items():
        for asset, weight in weights.items():
            rows.append({
                "Strategy": strategy_name,
                "Asset": asset,
                "Weight": weight
            })

    return pd.DataFrame(rows)


def create_optimization_summary(strategy_weights, expected_returns, covariance_matrix, risk_free_rate=0):
    rows = []

    for strategy_name, weights in strategy_weights.items():
        weights_array = weights.values

        expected_return = portfolio_expected_return(
            weights_array,
            expected_returns.values
        )

        expected_volatility = portfolio_volatility(
            weights_array,
            covariance_matrix.values
        )

        expected_sharpe = portfolio_sharpe(
            weights_array,
            expected_returns.values,
            covariance_matrix.values,
            risk_free_rate=risk_free_rate
        )

        rows.append({
            "Strategy": strategy_name,
            "Expected Annual Return": expected_return,
            "Expected Annual Volatility": expected_volatility,
            "Expected Sharpe Ratio": expected_sharpe,
            "Largest Asset": weights.sort_values(ascending=False).index[0],
            "Largest Weight": weights.max()
        })

    return pd.DataFrame(rows)


def optimize_for_target_return(expected_returns, covariance_matrix, target_return):
    """
    Finds the minimum-volatility portfolio for a specific target return.

    The optimisation is long-only:
    - each weight must be between 0% and 100%;
    - weights must sum to 100%;
    - portfolio expected return must match the target return.
    """

    number_of_assets = len(expected_returns)

    if number_of_assets == 1:
        return pd.Series([1.0])

    initial_guess = np.repeat(1 / number_of_assets, number_of_assets)
    bounds = tuple((0, 1) for _ in range(number_of_assets))

    constraints = (
        {
            "type": "eq",
            "fun": lambda weights: np.sum(weights) - 1
        },
        {
            "type": "eq",
            "fun": lambda weights: portfolio_expected_return(weights, expected_returns) - target_return
        },
    )

    try:
        result = minimize(
            volatility_objective,
            initial_guess,
            args=(covariance_matrix,),
            method="SLSQP",
            bounds=bounds,
            constraints=constraints
        )

        if not result.success:
            return pd.Series(dtype=float)

        return pd.Series(result.x)

    except Exception:
        return pd.Series(dtype=float)


def create_efficient_frontier(expected_returns, covariance_matrix, number_of_points=50, risk_free_rate=0):
    """
    Creates the efficient frontier using minimum-volatility portfolios for target returns.

    The line starts around the global minimum-volatility portfolio and moves towards
    the highest individual expected return available in the selected assets.
    """

    asset_names = expected_returns.index.tolist()
    expected_returns_values = expected_returns.values
    covariance_values = covariance_matrix.values
    number_of_assets = len(asset_names)

    if number_of_assets == 0:
        return pd.DataFrame()

    if number_of_assets == 1:
        weights = np.array([1.0])
        expected_return = portfolio_expected_return(weights, expected_returns_values)
        expected_volatility = portfolio_volatility(weights, covariance_values)
        expected_sharpe = portfolio_sharpe(
            weights,
            expected_returns_values,
            covariance_values,
            risk_free_rate=risk_free_rate
        )

        row = {
            "Target Annual Return": expected_return,
            "Expected Annual Return": expected_return,
            "Expected Annual Volatility": expected_volatility,
            "Expected Sharpe Ratio": expected_sharpe
        }
        row[asset_names[0]] = 1.0

        return pd.DataFrame([row])

    min_vol_weights = optimize_min_volatility(covariance_values)
    min_vol_weights.index = asset_names

    min_target_return = portfolio_expected_return(
        min_vol_weights.values,
        expected_returns_values
    )
    max_target_return = expected_returns.max()

    if not np.isfinite(min_target_return) or not np.isfinite(max_target_return):
        return pd.DataFrame()

    if max_target_return <= min_target_return:
        min_target_return = expected_returns.min()
        max_target_return = expected_returns.max()

    if np.isclose(min_target_return, max_target_return):
        target_returns = np.array([min_target_return])
    else:
        target_returns = np.linspace(min_target_return, max_target_return, number_of_points)

    rows = []

    for target_return in target_returns:
        weights = optimize_for_target_return(
            expected_returns=expected_returns_values,
            covariance_matrix=covariance_values,
            target_return=target_return
        )

        if weights.empty:
            continue

        weights.index = asset_names
        weights_array = weights.values

        expected_return = portfolio_expected_return(
            weights_array,
            expected_returns_values
        )
        expected_volatility = portfolio_volatility(
            weights_array,
            covariance_values
        )
        expected_sharpe = portfolio_sharpe(
            weights_array,
            expected_returns_values,
            covariance_values,
            risk_free_rate=risk_free_rate
        )

        row = {
            "Target Annual Return": target_return,
            "Expected Annual Return": expected_return,
            "Expected Annual Volatility": expected_volatility,
            "Expected Sharpe Ratio": expected_sharpe
        }

        for asset in asset_names:
            row[asset] = weights.loc[asset]

        rows.append(row)

    return pd.DataFrame(rows)


def create_random_portfolios(
    expected_returns,
    covariance_matrix,
    number_of_portfolios=5000,
    risk_free_rate=0,
    random_seed=42
):
    """
    Creates random long-only portfolios to visualise the risk-return universe.
    """

    asset_names = expected_returns.index.tolist()
    number_of_assets = len(asset_names)

    if number_of_assets == 0:
        return pd.DataFrame()

    rng = np.random.default_rng(random_seed)

    if number_of_assets == 1:
        random_weights = np.ones((number_of_portfolios, 1))
    else:
        random_weights = rng.dirichlet(
            alpha=np.ones(number_of_assets),
            size=number_of_portfolios
        )

    expected_returns_values = expected_returns.values
    covariance_values = covariance_matrix.values

    portfolio_returns = random_weights @ expected_returns_values
    portfolio_volatilities = np.sqrt(np.einsum(
        "ij,jk,ik->i",
        random_weights,
        covariance_values,
        random_weights
    ))

    portfolio_sharpes = np.where(
        portfolio_volatilities == 0,
        np.nan,
        (portfolio_returns - risk_free_rate) / portfolio_volatilities
    )

    rows = []

    for idx in range(number_of_portfolios):
        row = {
            "Portfolio ID": idx + 1,
            "Expected Annual Return": portfolio_returns[idx],
            "Expected Annual Volatility": portfolio_volatilities[idx],
            "Expected Sharpe Ratio": portfolio_sharpes[idx]
        }

        for asset_idx, asset in enumerate(asset_names):
            row[asset] = random_weights[idx, asset_idx]

        rows.append(row)

    return pd.DataFrame(rows)


def create_frontier_strategy_points(strategy_weights, expected_returns, covariance_matrix, risk_free_rate=0):
    """
    Creates expected risk-return points for the manual, equal-weighted and optimized strategies.
    """

    rows = []

    for strategy_name, weights in strategy_weights.items():
        weights_array = weights.values

        expected_return = portfolio_expected_return(
            weights_array,
            expected_returns.values
        )
        expected_volatility = portfolio_volatility(
            weights_array,
            covariance_matrix.values
        )
        expected_sharpe = portfolio_sharpe(
            weights_array,
            expected_returns.values,
            covariance_matrix.values,
            risk_free_rate=risk_free_rate
        )

        row = {
            "Strategy": strategy_name,
            "Expected Annual Return": expected_return,
            "Expected Annual Volatility": expected_volatility,
            "Expected Sharpe Ratio": expected_sharpe
        }

        for asset in weights.index:
            row[asset] = weights.loc[asset]

        rows.append(row)

    return pd.DataFrame(rows)


# ============================================================
# MONTE CARLO FUNCTIONS
# ============================================================

def simulate_monte_carlo(
    asset_returns,
    weights,
    number_of_simulations=5000,
    horizon_days=252,
    initial_investment=100,
    random_seed=42
):
    mean_returns = asset_returns.mean()
    covariance_matrix = asset_returns.cov()

    rng = np.random.default_rng(random_seed)

    simulated_asset_returns = rng.multivariate_normal(
        mean=mean_returns.values,
        cov=covariance_matrix.values,
        size=(number_of_simulations, horizon_days),
        check_valid="warn"
    )

    simulated_asset_returns = np.clip(simulated_asset_returns, -0.99, None)

    simulated_portfolio_returns = np.einsum(
        "sda,a->sd",
        simulated_asset_returns,
        weights.values
    )

    simulated_paths = initial_investment * np.cumprod(
        1 + simulated_portfolio_returns,
        axis=1
    )

    initial_column = np.full((number_of_simulations, 1), initial_investment)

    simulated_paths = np.concatenate(
        [initial_column, simulated_paths],
        axis=1
    )

    final_values = simulated_paths[:, -1]
    final_returns = final_values / initial_investment - 1

    running_peak = np.maximum.accumulate(simulated_paths, axis=1)
    drawdowns = simulated_paths / running_peak - 1
    max_drawdowns = drawdowns.min(axis=1)

    return simulated_paths, final_values, final_returns, max_drawdowns


def create_monte_carlo_summary(final_values, final_returns, max_drawdowns, initial_investment):
    final_values_series = pd.Series(final_values)
    final_returns_series = pd.Series(final_returns)
    max_drawdowns_series = pd.Series(max_drawdowns)

    summary = {
        "Initial Investment": initial_investment,
        "Mean Final Value": final_values_series.mean(),
        "Median Final Value": final_values_series.median(),
        "Minimum Final Value": final_values_series.min(),
        "Maximum Final Value": final_values_series.max(),
        "Final Value Percentile 5%": final_values_series.quantile(0.05),
        "Final Value Percentile 25%": final_values_series.quantile(0.25),
        "Final Value Percentile 50%": final_values_series.quantile(0.50),
        "Final Value Percentile 75%": final_values_series.quantile(0.75),
        "Final Value Percentile 95%": final_values_series.quantile(0.95),
        "Probability of Loss": (final_returns_series < 0).mean(),
        "Simulated VaR 95% Final Return": historical_var(final_returns_series, 0.95),
        "Simulated CVaR 95% Final Return": historical_cvar(final_returns_series, 0.95),
        "Mean Simulated Max Drawdown": max_drawdowns_series.mean(),
        "Worst Simulated Max Drawdown": max_drawdowns_series.min()
    }

    return pd.DataFrame({
        "Metric": list(summary.keys()),
        "Value": list(summary.values())
    })


# ============================================================
# INVESTMENT GROWTH FUNCTIONS
# ============================================================

def create_investment_growth_summary(investment_growth, initial_investment):
    rows = []

    for column in investment_growth.columns:
        clean_series = investment_growth[column].dropna()

        if clean_series.empty:
            continue

        final_value = clean_series.iloc[-1]
        gain_loss = final_value - initial_investment
        total_return = final_value / initial_investment - 1

        rows.append({
            "Series": column,
            "Initial Investment": initial_investment,
            "Final Value": final_value,
            "Gain/Loss": gain_loss,
            "Total Return": total_return
        })

    return pd.DataFrame(rows)


# ============================================================
# DISPLAY / EXCEL FUNCTIONS
# ============================================================

def format_percent_columns(df, columns):
    output = df.copy()

    for column in columns:
        if column in output.columns:
            output[column] = output[column].apply(
                lambda x: f"{x:.2%}" if pd.notna(x) and isinstance(x, (int, float, np.number)) else x
            )

    return output


def format_workbook(workbook, currency_symbol="$"):
    percent_keywords = [
        "Return",
        "CAGR",
        "Volatility",
        "Drawdown",
        "VaR",
        "CVaR",
        "Weight",
        "Probability"
    ]

    currency_format = f'"{currency_symbol}"#,##0.00'

    for worksheet in workbook.worksheets:
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions

        for cell in worksheet[1]:
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal="center")

        for col_idx, column_cells in enumerate(worksheet.columns, start=1):
            column_letter = get_column_letter(col_idx)
            header = worksheet.cell(row=1, column=col_idx).value
            header_text = str(header) if header is not None else ""

            max_length = 0

            for cell in column_cells:
                if cell.value is not None:
                    max_length = max(max_length, len(str(cell.value)))

                if (
                    cell.row > 1
                    and isinstance(cell.value, (int, float, np.number))
                    and any(keyword in header_text for keyword in percent_keywords)
                    and "Ratio" not in header_text
                    and "Value" not in header_text
                ):
                    cell.number_format = "0.00%"

            worksheet.column_dimensions[column_letter].width = min(max_length + 2, 45)

        if worksheet.title == "Monte Carlo Summary":
            for row in worksheet.iter_rows(min_row=2):
                metric_cell = row[0]
                value_cell = row[1]

                if not isinstance(metric_cell.value, str):
                    continue

                if not isinstance(value_cell.value, (int, float, np.number)):
                    continue

                if any(word in metric_cell.value for word in ["Probability", "Return", "Drawdown", "VaR", "CVaR"]):
                    value_cell.number_format = "0.00%"

                if any(word in metric_cell.value for word in ["Investment", "Value"]):
                    value_cell.number_format = currency_format

        if worksheet.title == "Investment Summary":
            for row in worksheet.iter_rows(min_row=2):
                for cell in row:
                    header_text = str(worksheet.cell(row=1, column=cell.column).value)

                    if not isinstance(cell.value, (int, float, np.number)):
                        continue

                    if header_text in ["Initial Investment", "Final Value", "Gain/Loss"]:
                        cell.number_format = currency_format

                    if header_text == "Total Return":
                        cell.number_format = "0.00%"

        if worksheet.title == "Investment Growth":
            for row in worksheet.iter_rows(min_row=2):
                for cell in row:
                    if isinstance(cell.value, (int, float, np.number)):
                        cell.number_format = currency_format


def create_excel_export(
    portfolio_name,
    benchmark_name,
    selected_strategy_name,
    selected_construction_method,
    currency_symbol,
    prices,
    asset_returns,
    benchmark_returns,
    strategy_returns,
    strategy_plus_benchmark_returns,
    performance_base_100,
    investment_growth,
    investment_growth_summary,
    drawdowns,
    monthly_returns,
    metrics_table,
    strategy_weights_table,
    optimization_summary,
    efficient_frontier,
    random_portfolios,
    frontier_strategy_points,
    rolling_volatility,
    rolling_sharpe,
    monte_carlo_summary
):
    output = io.BytesIO()

    assumptions = pd.DataFrame({
        "Field": [
            "Portfolio Name",
            "Selected Strategy",
            "Construction Method",
            "Benchmark Name",
            "Currency Symbol",
            "Note"
        ],
        "Value": [
            portfolio_name,
            selected_strategy_name,
            selected_construction_method,
            benchmark_name,
            currency_symbol,
            "Currency symbol is for display only. Historical analysis, optimization and Monte Carlo are educational only."
        ]
    })

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        assumptions.to_excel(writer, sheet_name="Assumptions", index=False)
        strategy_weights_table.to_excel(writer, sheet_name="Strategy Weights", index=False)
        optimization_summary.to_excel(writer, sheet_name="Optimization Summary", index=False)
        efficient_frontier.to_excel(writer, sheet_name="Efficient Frontier", index=False)
        random_portfolios.to_excel(writer, sheet_name="Random Portfolios", index=False)
        frontier_strategy_points.to_excel(writer, sheet_name="Frontier Strategy Points", index=False)
        prices.to_excel(writer, sheet_name="Prices")
        asset_returns.to_excel(writer, sheet_name="Asset Returns")
        benchmark_returns.to_frame(benchmark_name).to_excel(writer, sheet_name="Benchmark Returns")
        strategy_returns.to_excel(writer, sheet_name="Strategy Returns")
        strategy_plus_benchmark_returns.to_excel(writer, sheet_name="Strategy Benchmark")
        performance_base_100.to_excel(writer, sheet_name="Performance Base 100")
        investment_growth.to_excel(writer, sheet_name="Investment Growth")
        investment_growth_summary.to_excel(writer, sheet_name="Investment Summary", index=False)
        drawdowns.to_excel(writer, sheet_name="Drawdowns")
        monthly_returns.to_excel(writer, sheet_name="Monthly Returns")
        metrics_table.to_excel(writer, sheet_name="Metrics", index=False)
        rolling_volatility.to_excel(writer, sheet_name="Rolling Volatility")
        rolling_sharpe.to_excel(writer, sheet_name="Rolling Sharpe")
        monte_carlo_summary.to_excel(writer, sheet_name="Monte Carlo Summary", index=False)

        format_workbook(writer.book, currency_symbol=currency_symbol)

    output.seek(0)

    return output


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:
    st.title("⚙️ App Settings")

    with st.expander("1. Portfolio Setup", expanded=True):
        portfolio_name = st.text_input(
            "Portfolio name",
            value="My Portfolio"
        ).strip()

        if portfolio_name == "":
            portfolio_name = "Unnamed Portfolio"

        selected_construction_method = st.radio(
            "Portfolio construction method",
            ["Manual weights", "Equal weighted"],
            index=0
        )

        currency_symbol = st.selectbox(
            "Display currency symbol",
            ["$", "€", "£", "Kz"],
            index=0
        )

        historical_investment_amount = st.number_input(
            "Historical investment amount",
            min_value=1.0,
            value=10000.0,
            step=1000.0,
            help="Amount invested at the start date for the Investment Growth tab."
        )

    with st.expander("2. Portfolio Tickers and Weights", expanded=True):
        st.caption(
            "Create your own portfolio here. Default tickers are only SPY and QQQ. "
            "You may add or remove rows manually."
        )

        weights_input = st.data_editor(
            DEFAULT_PORTFOLIO,
            num_rows="dynamic",
            width="stretch",
            key="portfolio_weights_editor",
            column_config={
                "Ticker": st.column_config.TextColumn("Ticker"),
                "Weight": st.column_config.NumberColumn("Weight", min_value=0.0, step=0.01, format="%.4f")
            }
        )

    with st.expander("3. Benchmark Setup", expanded=True):
        benchmark_mode = st.radio(
            "Benchmark type",
            ["Single benchmark ticker", "Custom benchmark portfolio"],
            index=0
        )

        if benchmark_mode == "Single benchmark ticker":
            benchmark_ticker = st.text_input(
                "Single benchmark ticker",
                value="SPY"
            ).upper().strip()

            benchmark_portfolio_name = benchmark_ticker

        else:
            benchmark_portfolio_name = st.text_input(
                "Benchmark portfolio name",
                value="Benchmark Portfolio"
            ).strip()

            if benchmark_portfolio_name == "":
                benchmark_portfolio_name = "Benchmark Portfolio"

            benchmark_ticker = "SPY"

    with st.expander("4. Benchmark Portfolio Tickers and Weights", expanded=False):
        if benchmark_mode == "Custom benchmark portfolio":
            st.caption(
                "Create the benchmark portfolio manually here. "
                "Default tickers are only SPY and QQQ."
            )

            benchmark_weights_input = st.data_editor(
                DEFAULT_BENCHMARK_PORTFOLIO,
                num_rows="dynamic",
                width="stretch",
                key="benchmark_weights_editor",
                column_config={
                    "Ticker": st.column_config.TextColumn("Ticker"),
                    "Weight": st.column_config.NumberColumn("Weight", min_value=0.0, step=0.01, format="%.4f")
                }
            )

        else:
            st.info("This section is only used when benchmark type is Custom benchmark portfolio.")
            benchmark_weights_input = DEFAULT_BENCHMARK_PORTFOLIO.copy()

    with st.expander("5. Rolling Metrics", expanded=False):
        rolling_window = st.slider(
            "Rolling window trading days",
            min_value=63,
            max_value=252,
            value=126,
            step=21
        )

    with st.expander("6. Optimization", expanded=False):
        risk_free_rate = st.number_input(
            "Risk-free rate used for Max Sharpe",
            min_value=0.0,
            max_value=0.20,
            value=0.0,
            step=0.01,
            format="%.2f"
        )

        efficient_frontier_points = st.slider(
            "Efficient frontier points",
            min_value=20,
            max_value=100,
            value=50,
            step=10
        )

        random_portfolios_count = st.slider(
            "Random portfolios for efficient frontier",
            min_value=1000,
            max_value=20000,
            value=5000,
            step=1000
        )

        st.caption("Optimization is long-only: weights between 0% and 100%.")

    with st.expander("7. Dates", expanded=True):
        start_date = st.date_input(
            "Start date",
            value=pd.to_datetime("2020-01-01")
        )

        end_date = st.date_input(
            "End date",
            value=pd.Timestamp.today()
        )

    with st.expander("8. Monte Carlo", expanded=False):
        number_of_simulations = st.slider(
            "Number of simulations",
            min_value=1000,
            max_value=20000,
            value=5000,
            step=1000
        )

        horizon_days = st.slider(
            "Simulation horizon days",
            min_value=63,
            max_value=756,
            value=252,
            step=63
        )

        initial_investment = st.number_input(
            "Monte Carlo initial investment",
            min_value=1.0,
            value=100.0,
            step=10.0
        )

        random_seed = st.number_input(
            "Random seed",
            min_value=1,
            value=42,
            step=1
        )

    refresh_data = st.button("Refresh data")

    if refresh_data:
        st.cache_data.clear()
        st.rerun()


# ============================================================
# DATA PREPARATION
# ============================================================

manual_weights = clean_weights_table(weights_input)

if manual_weights.empty:
    st.error("Please add at least one valid ticker and weight in the portfolio table.")
    st.stop()

asset_tickers = list(manual_weights.index)

if benchmark_mode == "Single benchmark ticker":
    if benchmark_ticker == "":
        st.error("Please provide a valid benchmark ticker.")
        st.stop()

    benchmark_name = benchmark_ticker
    benchmark_tickers = [benchmark_ticker]
    benchmark_weights = None

else:
    benchmark_weights = clean_weights_table(benchmark_weights_input)

    if benchmark_weights.empty:
        st.error("Please add at least one valid ticker and weight in the benchmark portfolio table.")
        st.stop()

    benchmark_name = benchmark_portfolio_name
    benchmark_tickers = list(benchmark_weights.index)

all_tickers = list(dict.fromkeys(asset_tickers + benchmark_tickers))

prices = download_prices(
    tickers=all_tickers,
    start_date=start_date,
    end_date=end_date
)

if prices.empty:
    st.error("No price data was downloaded. Check tickers, dates or internet connection.")
    st.stop()

missing_tickers = [ticker for ticker in all_tickers if ticker not in prices.columns]

if missing_tickers:
    st.warning(f"Missing tickers from downloaded data: {missing_tickers}")

available_assets = [ticker for ticker in asset_tickers if ticker in prices.columns]

if len(available_assets) == 0:
    st.error("None of the portfolio assets were downloaded successfully.")
    st.stop()

manual_weights = manual_weights.loc[available_assets]
manual_weights = normalize_weights(manual_weights)

if benchmark_mode == "Single benchmark ticker":
    if benchmark_ticker not in prices.columns:
        st.error(f"Benchmark ticker {benchmark_ticker} was not downloaded successfully.")
        st.stop()

else:
    available_benchmark_assets = [ticker for ticker in benchmark_tickers if ticker in prices.columns]

    if len(available_benchmark_assets) == 0:
        st.error("None of the benchmark portfolio assets were downloaded successfully.")
        st.stop()

    benchmark_weights = benchmark_weights.loc[available_benchmark_assets]
    benchmark_weights = normalize_weights(benchmark_weights)

returns = calculate_returns(prices)

if len(returns) < 30:
    st.error("Not enough return observations. Please choose a wider date range.")
    st.stop()

asset_returns = returns[manual_weights.index].copy()

if benchmark_mode == "Single benchmark ticker":
    benchmark_returns = returns[benchmark_ticker].copy()
    benchmark_returns.name = benchmark_name

else:
    benchmark_asset_returns = returns[benchmark_weights.index].copy()
    benchmark_returns = calculate_portfolio_returns(benchmark_asset_returns, benchmark_weights)
    benchmark_returns.name = benchmark_name

strategy_weights, expected_returns, covariance_matrix = create_strategy_weights(
    asset_returns=asset_returns,
    manual_weights=manual_weights,
    portfolio_name=portfolio_name,
    risk_free_rate=risk_free_rate
)

manual_strategy_name = f"{portfolio_name} - Manual"
equal_weighted_strategy_name = f"{portfolio_name} - Equal Weighted"

if selected_construction_method == "Manual weights":
    selected_strategy_name = manual_strategy_name
else:
    selected_strategy_name = equal_weighted_strategy_name

strategy_returns = create_strategy_returns(
    asset_returns=asset_returns,
    strategy_weights=strategy_weights
)

if benchmark_name in strategy_returns.columns:
    benchmark_name = f"{benchmark_name} Benchmark"
    benchmark_returns.name = benchmark_name

strategy_plus_benchmark_returns = pd.concat(
    [strategy_returns, benchmark_returns],
    axis=1
).dropna()

selected_portfolio_returns = strategy_returns[selected_strategy_name].copy()
selected_portfolio_returns.name = selected_strategy_name

selected_vs_benchmark_returns = pd.concat(
    [selected_portfolio_returns, benchmark_returns],
    axis=1
).dropna()

if selected_vs_benchmark_returns.empty:
    st.error("No overlapping return data between selected portfolio and benchmark. Check tickers and date range.")
    st.stop()

strategy_cumulative_growth = (1 + strategy_plus_benchmark_returns).cumprod()
selected_cumulative_growth = (1 + selected_vs_benchmark_returns).cumprod()

performance_base_100 = strategy_cumulative_growth / strategy_cumulative_growth.iloc[0] * 100
selected_performance_base_100 = selected_cumulative_growth / selected_cumulative_growth.iloc[0] * 100

investment_growth = selected_cumulative_growth / selected_cumulative_growth.iloc[0] * historical_investment_amount

all_strategies_investment_growth = (
    strategy_cumulative_growth / strategy_cumulative_growth.iloc[0] * historical_investment_amount
)

investment_growth_summary = create_investment_growth_summary(
    investment_growth=investment_growth,
    initial_investment=historical_investment_amount
)

drawdowns = calculate_drawdowns(strategy_plus_benchmark_returns)
selected_drawdowns = calculate_drawdowns(selected_vs_benchmark_returns)

monthly_returns = calculate_monthly_returns(strategy_plus_benchmark_returns)

metrics_table = calculate_metric_table(strategy_plus_benchmark_returns)

rolling_volatility, rolling_sharpe, rolling_beta, rolling_correlation = calculate_rolling_metrics(
    portfolio_returns=selected_portfolio_returns,
    benchmark_returns=benchmark_returns,
    rolling_window=rolling_window
)

strategy_weights_table = create_weights_table(strategy_weights)

optimization_summary = create_optimization_summary(
    strategy_weights=strategy_weights,
    expected_returns=expected_returns,
    covariance_matrix=covariance_matrix,
    risk_free_rate=risk_free_rate
)

efficient_frontier = create_efficient_frontier(
    expected_returns=expected_returns,
    covariance_matrix=covariance_matrix,
    number_of_points=efficient_frontier_points,
    risk_free_rate=risk_free_rate
)

random_portfolios = create_random_portfolios(
    expected_returns=expected_returns,
    covariance_matrix=covariance_matrix,
    number_of_portfolios=random_portfolios_count,
    risk_free_rate=risk_free_rate,
    random_seed=random_seed
)

frontier_strategy_points = create_frontier_strategy_points(
    strategy_weights=strategy_weights,
    expected_returns=expected_returns,
    covariance_matrix=covariance_matrix,
    risk_free_rate=risk_free_rate
)

selected_weights = strategy_weights[selected_strategy_name]

simulated_paths, final_values, final_returns, simulated_max_drawdowns = simulate_monte_carlo(
    asset_returns=asset_returns,
    weights=selected_weights,
    number_of_simulations=number_of_simulations,
    horizon_days=horizon_days,
    initial_investment=initial_investment,
    random_seed=random_seed
)

monte_carlo_summary = create_monte_carlo_summary(
    final_values=final_values,
    final_returns=final_returns,
    max_drawdowns=simulated_max_drawdowns,
    initial_investment=initial_investment
)


# ============================================================
# APP HEADER
# ============================================================

st.title("📊 QuantStats Portfolio App")
st.caption("Clean version — you manually create the portfolio and benchmark portfolio")

st.markdown(
    f"""
### Portfolio analysed: **{portfolio_name}**

Selected construction method: **{selected_construction_method}**

Selected strategy: **{selected_strategy_name}**

Benchmark: **{benchmark_name}**
"""
)

st.info(
    f"Currency symbol **{currency_symbol}** is used only for display. "
    "It does not convert prices or returns between currencies."
)


# ============================================================
# TABS
# ============================================================

tabs = st.tabs([
    "Executive Summary",
    "Portfolio Performance",
    "Optimized Portfolios",
    "Efficient Frontier",
    "Benchmark Comparison",
    "Drawdowns",
    "Rolling Metrics",
    "Distribution",
    "Tail Risk",
    "Investment Growth",
    "Monte Carlo",
    "Data & Export"
])


# ============================================================
# TAB 1 - EXECUTIVE SUMMARY
# ============================================================

with tabs[0]:
    st.subheader("Executive Summary")

    selected_row = metrics_table[metrics_table["Series"] == selected_strategy_name].iloc[0]
    benchmark_row = metrics_table[metrics_table["Series"] == benchmark_name].iloc[0]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Selected Portfolio Total Return",
        f"{selected_row['Total Return']:.2%}",
        delta=f"Benchmark: {benchmark_row['Total Return']:.2%}"
    )

    col2.metric(
        "Selected Portfolio CAGR",
        f"{selected_row['CAGR']:.2%}",
        delta=f"Benchmark: {benchmark_row['CAGR']:.2%}"
    )

    col3.metric(
        "Selected Portfolio Sharpe",
        f"{selected_row['Sharpe Ratio']:.2f}",
        delta=f"Benchmark: {benchmark_row['Sharpe Ratio']:.2f}"
    )

    col4.metric(
        "Selected Portfolio Max Drawdown",
        f"{selected_row['Max Drawdown']:.2%}",
        delta=f"Benchmark: {benchmark_row['Max Drawdown']:.2%}"
    )

    st.markdown("### Selected Portfolio Weights")

    selected_weights_display = pd.DataFrame({
        "Asset": selected_weights.index,
        "Weight": selected_weights.values
    })

    selected_weights_display["Weight"] = selected_weights_display["Weight"].map(lambda x: f"{x:.2%}")

    st.dataframe(
        make_streamlit_safe_dataframe(selected_weights_display),
        width="stretch",
        hide_index=True
    )

    if benchmark_mode == "Custom benchmark portfolio":
        st.markdown("### Benchmark Portfolio Weights")

        benchmark_weights_display = pd.DataFrame({
            "Asset": benchmark_weights.index,
            "Weight": benchmark_weights.values
        })

        benchmark_weights_display["Weight"] = benchmark_weights_display["Weight"].map(lambda x: f"{x:.2%}")

        st.dataframe(
            make_streamlit_safe_dataframe(benchmark_weights_display),
            width="stretch",
            hide_index=True
        )

    st.markdown("### Metrics Table")

    percent_columns = [
        "Total Return",
        "CAGR",
        "Annualized Volatility",
        "Max Drawdown",
        "Best Daily Return",
        "Worst Daily Return",
        "Historical VaR 95%",
        "Historical CVaR 95%"
    ]

    metrics_display = format_percent_columns(metrics_table, percent_columns)

    st.dataframe(
        make_streamlit_safe_dataframe(metrics_display),
        width="stretch",
        hide_index=True
    )


# ============================================================
# TAB 2 - PORTFOLIO PERFORMANCE
# ============================================================

with tabs[1]:
    st.subheader("Portfolio Performance")

    fig = px.line(
        selected_performance_base_100,
        x=selected_performance_base_100.index,
        y=selected_performance_base_100.columns,
        title=f"{selected_strategy_name} vs {benchmark_name} — Performance Base 100"
    )

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Performance Index Base 100",
        legend_title="Series",
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    st.markdown("### All Strategies Performance")

    fig = px.line(
        performance_base_100,
        x=performance_base_100.index,
        y=performance_base_100.columns,
        title="All Portfolio Strategies vs Benchmark — Performance Base 100"
    )

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Performance Index Base 100",
        legend_title="Series",
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    st.markdown("### Monthly Returns")

    monthly_display = monthly_returns.copy()
    monthly_display.index = monthly_display.index.strftime("%Y-%m-%d")

    monthly_display_formatted = monthly_display.copy()

    for column in monthly_display_formatted.columns:
        monthly_display_formatted[column] = monthly_display_formatted[column].map(
            lambda x: f"{x:.2%}" if pd.notna(x) else ""
        )

    st.dataframe(
        make_streamlit_safe_dataframe(monthly_display_formatted),
        width="stretch"
    )


# ============================================================
# TAB 3 - OPTIMIZED PORTFOLIOS
# ============================================================

with tabs[2]:
    st.subheader("Optimized Portfolios")

    st.markdown(
        """
This section compares:

1. Manual portfolio;
2. Equal-weighted portfolio;
3. Minimum volatility portfolio;
4. Maximum Sharpe portfolio.

The optimized portfolios are long-only and based on historical returns and covariance.
"""
    )

    weights_table_display = strategy_weights_table.copy()
    weights_table_display["Weight"] = weights_table_display["Weight"].map(lambda x: f"{x:.2%}")

    st.dataframe(
        make_streamlit_safe_dataframe(weights_table_display),
        width="stretch",
        hide_index=True
    )

    fig = px.bar(
        strategy_weights_table,
        x="Asset",
        y="Weight",
        color="Strategy",
        barmode="group",
        title="Portfolio Strategy Weights Comparison"
    )

    fig.update_layout(
        xaxis_title="Asset",
        yaxis_title="Weight",
        yaxis_tickformat=".0%",
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    optimization_display = format_percent_columns(
        optimization_summary,
        [
            "Expected Annual Return",
            "Expected Annual Volatility",
            "Largest Weight"
        ]
    )

    st.markdown("### Expected Optimization Summary")

    st.dataframe(
        make_streamlit_safe_dataframe(optimization_display),
        width="stretch",
        hide_index=True
    )

    risk_return_df = metrics_table[metrics_table["Series"] != benchmark_name].copy()

    fig = px.scatter(
        risk_return_df,
        x="Annualized Volatility",
        y="CAGR",
        text="Series",
        size="Sharpe Ratio",
        title="Historical Risk-Return Comparison of Portfolio Strategies"
    )

    fig.update_traces(textposition="top center")

    fig.update_layout(
        xaxis_title="Annualized Volatility",
        yaxis_title="CAGR",
        xaxis_tickformat=".0%",
        yaxis_tickformat=".0%",
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    st.warning(
        "Optimized portfolios can suffer from overfitting. "
        "A Max Sharpe portfolio can become concentrated in a small number of assets."
    )


# ============================================================
# TAB 4 - EFFICIENT FRONTIER
# ============================================================

with tabs[3]:
    st.subheader("Efficient Frontier")

    st.markdown(
        """
This section shows the **expected risk-return universe** for the selected portfolio assets.

It includes:

1. random long-only portfolios;
2. the efficient frontier line;
3. points for the manual, equal-weighted, minimum-volatility and maximum-Sharpe strategies.

The calculation uses historical annualised expected returns and the historical annualised covariance matrix.
"""
    )

    if efficient_frontier.empty or random_portfolios.empty:
        st.warning("Efficient frontier could not be calculated for the selected data.")
    else:
        fig = px.scatter(
            random_portfolios,
            x="Expected Annual Volatility",
            y="Expected Annual Return",
            color="Expected Sharpe Ratio",
            hover_data={
                "Portfolio ID": True,
                "Expected Annual Volatility": ":.2%",
                "Expected Annual Return": ":.2%",
                "Expected Sharpe Ratio": ":.2f"
            },
            title="Efficient Frontier — Random Portfolios and Strategy Points"
        )

        fig.update_traces(
            marker=dict(size=5, opacity=0.35),
            selector=dict(mode="markers")
        )

        fig.add_trace(
            go.Scatter(
                x=efficient_frontier["Expected Annual Volatility"],
                y=efficient_frontier["Expected Annual Return"],
                mode="lines",
                name="Efficient Frontier",
                line=dict(width=4),
                hovertemplate=(
                    "Efficient Frontier<br>"
                    "Expected Volatility: %{x:.2%}<br>"
                    "Expected Return: %{y:.2%}<extra></extra>"
                )
            )
        )

        fig.add_trace(
            go.Scatter(
                x=frontier_strategy_points["Expected Annual Volatility"],
                y=frontier_strategy_points["Expected Annual Return"],
                mode="markers+text",
                name="Portfolio Strategies",
                text=frontier_strategy_points["Strategy"],
                textposition="top center",
                marker=dict(size=13, symbol="diamond"),
                hovertemplate=(
                    "%{text}<br>"
                    "Expected Volatility: %{x:.2%}<br>"
                    "Expected Return: %{y:.2%}<extra></extra>"
                )
            )
        )

        fig.update_layout(
            xaxis_title="Expected Annual Volatility",
            yaxis_title="Expected Annual Return",
            xaxis_tickformat=".0%",
            yaxis_tickformat=".0%",
            legend_title="Series",
            height=650
        )

        st.plotly_chart(fig, width="stretch")

        st.markdown("### Strategy Points on the Frontier")

        strategy_points_display = format_percent_columns(
            frontier_strategy_points,
            [
                "Expected Annual Return",
                "Expected Annual Volatility"
            ]
        )

        for column in asset_returns.columns:
            if column in strategy_points_display.columns:
                strategy_points_display[column] = strategy_points_display[column].apply(
                    lambda x: f"{x:.2%}" if pd.notna(x) and isinstance(x, (int, float, np.number)) else x
                )

        st.dataframe(
            make_streamlit_safe_dataframe(strategy_points_display),
            width="stretch",
            hide_index=True
        )

        st.markdown("### Efficient Frontier Table")

        frontier_display = efficient_frontier.copy()

        percent_columns_frontier = [
            "Target Annual Return",
            "Expected Annual Return",
            "Expected Annual Volatility"
        ] + asset_returns.columns.tolist()

        frontier_display = format_percent_columns(
            frontier_display,
            percent_columns_frontier
        )

        st.dataframe(
            make_streamlit_safe_dataframe(frontier_display),
            width="stretch",
            hide_index=True
        )

        st.info(
            "Interpretation: portfolios above and to the left are better because they offer higher expected return "
            "for lower expected volatility. The efficient frontier shows the minimum expected volatility available "
            "for each target expected return."
        )

        st.warning(
            "This is an in-sample optimisation based on historical returns and covariance. "
            "It should be used for learning and scenario analysis, not as a prediction of future performance."
        )


# ============================================================
# TAB 5 - BENCHMARK COMPARISON
# ============================================================

with tabs[4]:
    st.subheader("Benchmark Comparison")

    st.markdown(
        f"""
Benchmark mode selected: **{benchmark_mode}**

Benchmark used in the analysis: **{benchmark_name}**
"""
    )

    comparison_table = metrics_table[
        metrics_table["Series"].isin([selected_strategy_name, benchmark_name])
    ].copy()

    comparison_display = format_percent_columns(
        comparison_table,
        [
            "Total Return",
            "CAGR",
            "Annualized Volatility",
            "Max Drawdown",
            "Best Daily Return",
            "Worst Daily Return",
            "Historical VaR 95%",
            "Historical CVaR 95%"
        ]
    )

    st.dataframe(
        make_streamlit_safe_dataframe(comparison_display),
        width="stretch",
        hide_index=True
    )

    comparison_metrics = comparison_table.set_index("Series")[[
        "Total Return",
        "CAGR",
        "Annualized Volatility",
        "Sharpe Ratio",
        "Max Drawdown"
    ]].T

    fig = px.bar(
        comparison_metrics,
        x=comparison_metrics.index,
        y=comparison_metrics.columns,
        barmode="group",
        title="Selected Portfolio vs Benchmark — Key Metrics"
    )

    fig.update_layout(
        xaxis_title="Metric",
        yaxis_title="Value",
        height=550
    )

    st.plotly_chart(fig, width="stretch")


# ============================================================
# TAB 6 - DRAWDOWNS
# ============================================================

with tabs[5]:
    st.subheader("Drawdown Analysis")

    fig = px.line(
        selected_drawdowns,
        x=selected_drawdowns.index,
        y=selected_drawdowns.columns,
        title=f"{selected_strategy_name} vs {benchmark_name} — Drawdowns"
    )

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Drawdown",
        legend_title="Series",
        yaxis_tickformat=".0%",
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    st.markdown("### All Strategies Drawdowns")

    fig = px.line(
        drawdowns,
        x=drawdowns.index,
        y=drawdowns.columns,
        title="All Strategies Drawdowns"
    )

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Drawdown",
        legend_title="Series",
        yaxis_tickformat=".0%",
        height=550
    )

    st.plotly_chart(fig, width="stretch")


# ============================================================
# TAB 7 - ROLLING METRICS
# ============================================================

with tabs[6]:
    st.subheader("Rolling Metrics")

    st.markdown(f"Rolling window: **{rolling_window} trading days**")

    fig = px.line(
        rolling_volatility.dropna(),
        x=rolling_volatility.dropna().index,
        y=rolling_volatility.columns,
        title=f"{selected_strategy_name} vs {benchmark_name} — Rolling Volatility"
    )

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Annualized Volatility",
        yaxis_tickformat=".0%",
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    fig = px.line(
        rolling_sharpe.dropna(),
        x=rolling_sharpe.dropna().index,
        y=rolling_sharpe.columns,
        title=f"{selected_strategy_name} vs {benchmark_name} — Rolling Sharpe"
    )

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Rolling Sharpe",
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    rolling_beta_corr = pd.DataFrame({
        "Rolling Beta": rolling_beta,
        "Rolling Correlation": rolling_correlation
    }).dropna()

    fig = px.line(
        rolling_beta_corr,
        x=rolling_beta_corr.index,
        y=rolling_beta_corr.columns,
        title=f"{selected_strategy_name} — Rolling Beta and Correlation vs {benchmark_name}"
    )

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Value",
        height=550
    )

    st.plotly_chart(fig, width="stretch")


# ============================================================
# TAB 8 - DISTRIBUTION
# ============================================================

with tabs[7]:
    st.subheader("Return Distribution")

    selected_series = st.selectbox(
        "Select series",
        strategy_plus_benchmark_returns.columns,
        index=0
    )

    fig = px.histogram(
        strategy_plus_benchmark_returns,
        x=selected_series,
        nbins=70,
        title=f"{selected_series} — Daily Return Distribution"
    )

    fig.update_layout(
        xaxis_title="Daily Return",
        yaxis_tickformat=".0%",
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    fig = px.box(
        strategy_plus_benchmark_returns,
        y=strategy_plus_benchmark_returns.columns,
        title="Daily Returns Boxplot"
    )

    fig.update_layout(
        yaxis_title="Daily Return",
        yaxis_tickformat=".0%",
        height=550
    )

    st.plotly_chart(fig, width="stretch")


# ============================================================
# TAB 9 - TAIL RISK
# ============================================================

with tabs[8]:
    st.subheader("Tail Risk")

    tail_risk_table = metrics_table[[
        "Series",
        "Historical VaR 95%",
        "Historical CVaR 95%",
        "Worst Daily Return",
        "Skewness",
        "Excess Kurtosis"
    ]].copy()

    tail_risk_display = format_percent_columns(
        tail_risk_table,
        ["Historical VaR 95%", "Historical CVaR 95%", "Worst Daily Return"]
    )

    st.dataframe(
        make_streamlit_safe_dataframe(tail_risk_display),
        width="stretch",
        hide_index=True
    )

    var_cvar_plot = metrics_table.set_index("Series")[[
        "Historical VaR 95%",
        "Historical CVaR 95%"
    ]].T

    fig = px.bar(
        var_cvar_plot,
        x=var_cvar_plot.index,
        y=var_cvar_plot.columns,
        barmode="group",
        title="Historical VaR and CVaR 95%"
    )

    fig.update_layout(
        xaxis_title="Risk Metric",
        yaxis_title="Return / Loss Threshold",
        yaxis_tickformat=".0%",
        height=550
    )

    st.plotly_chart(fig, width="stretch")


# ============================================================
# TAB 10 - INVESTMENT GROWTH
# ============================================================

with tabs[9]:
    st.subheader("Investment Growth")

    st.markdown(
        f"""
This section shows how much your investment would be worth today if you invested
**{format_currency(historical_investment_amount, currency_symbol)}**
at the selected start date.

Selected strategy: **{selected_strategy_name}**

Benchmark: **{benchmark_name}**
"""
    )

    if not investment_growth_summary.empty:
        selected_investment_row = investment_growth_summary[
            investment_growth_summary["Series"] == selected_strategy_name
        ].iloc[0]

        benchmark_investment_row = investment_growth_summary[
            investment_growth_summary["Series"] == benchmark_name
        ].iloc[0]

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Initial Investment",
            format_currency(historical_investment_amount, currency_symbol)
        )

        col2.metric(
            "Selected Portfolio Final Value",
            format_currency(selected_investment_row["Final Value"], currency_symbol),
            delta=format_currency(selected_investment_row["Gain/Loss"], currency_symbol)
        )

        col3.metric(
            "Benchmark Final Value",
            format_currency(benchmark_investment_row["Final Value"], currency_symbol),
            delta=format_currency(benchmark_investment_row["Gain/Loss"], currency_symbol)
        )

        col4.metric(
            "Selected Portfolio Total Return",
            f"{selected_investment_row['Total Return']:.2%}",
            delta=f"Benchmark: {benchmark_investment_row['Total Return']:.2%}"
        )

    st.markdown("### Investment Growth Over Time")

    fig = px.line(
        investment_growth,
        x=investment_growth.index,
        y=investment_growth.columns,
        title=(
            f"Growth of {format_currency(historical_investment_amount, currency_symbol)} "
            f"Since Start Date"
        )
    )

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title=f"Portfolio Value ({currency_symbol})",
        legend_title="Series",
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    st.markdown("### Investment Growth Summary")

    investment_growth_display = investment_growth_summary.copy()

    for column in ["Initial Investment", "Final Value", "Gain/Loss"]:
        investment_growth_display[column] = investment_growth_display[column].map(
            lambda x: format_currency(x, currency_symbol)
        )

    investment_growth_display["Total Return"] = investment_growth_display["Total Return"].map(
        lambda x: f"{x:.2%}"
    )

    st.dataframe(
        make_streamlit_safe_dataframe(investment_growth_display),
        width="stretch",
        hide_index=True
    )

    st.markdown("### Selected Portfolio Allocation")

    allocation_df = pd.DataFrame({
        "Asset": selected_weights.index,
        "Weight": selected_weights.values
    })

    fig = px.pie(
        allocation_df,
        names="Asset",
        values="Weight",
        title=f"{selected_strategy_name} — Portfolio Allocation"
    )

    fig.update_traces(
        textposition="inside",
        textinfo="percent+label"
    )

    fig.update_layout(
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    st.info(
        "The investment growth calculation assumes a buy-and-hold investment from the start date. "
        "It does not include taxes, transaction costs, dividends not reflected in adjusted prices, or currency conversion."
    )


# ============================================================
# TAB 11 - MONTE CARLO
# ============================================================

with tabs[10]:
    st.subheader("Monte Carlo Simulation")

    st.markdown(
        f"""
Simulation settings:

- Selected strategy: **{selected_strategy_name}**
- Number of simulations: **{number_of_simulations:,}**
- Horizon: **{horizon_days} trading days**
- Initial investment: **{format_currency(initial_investment, currency_symbol)}**
- Model: **Multivariate normal daily returns**
"""
    )

    sample_count = min(100, simulated_paths.shape[0])
    sample_paths_df = pd.DataFrame(simulated_paths[:sample_count].T)

    fig = px.line(
        sample_paths_df,
        title=f"{selected_strategy_name} — Monte Carlo Sample Paths"
    )

    fig.update_layout(
        xaxis_title="Simulated Trading Days",
        yaxis_title=f"Portfolio Value ({currency_symbol})",
        showlegend=False,
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    percentile_paths = pd.DataFrame({
        "Percentile 5%": np.percentile(simulated_paths, 5, axis=0),
        "Percentile 25%": np.percentile(simulated_paths, 25, axis=0),
        "Percentile 50%": np.percentile(simulated_paths, 50, axis=0),
        "Percentile 75%": np.percentile(simulated_paths, 75, axis=0),
        "Percentile 95%": np.percentile(simulated_paths, 95, axis=0)
    })

    fig = px.line(
        percentile_paths,
        title=f"{selected_strategy_name} — Monte Carlo Percentile Paths"
    )

    fig.update_layout(
        xaxis_title="Simulated Trading Days",
        yaxis_title=f"Portfolio Value ({currency_symbol})",
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    fig = px.histogram(
        x=final_values,
        nbins=70,
        title=f"{selected_strategy_name} — Distribution of Simulated Final Values"
    )

    fig.update_layout(
        xaxis_title=f"Final Portfolio Value ({currency_symbol})",
        yaxis_title="Frequency",
        height=550
    )

    st.plotly_chart(fig, width="stretch")

    st.markdown("### Monte Carlo Summary")

    currency_metrics = [
        "Initial Investment",
        "Mean Final Value",
        "Median Final Value",
        "Minimum Final Value",
        "Maximum Final Value",
        "Final Value Percentile 5%",
        "Final Value Percentile 25%",
        "Final Value Percentile 50%",
        "Final Value Percentile 75%",
        "Final Value Percentile 95%"
    ]

    percent_metrics = [
        "Probability of Loss",
        "Simulated VaR 95% Final Return",
        "Simulated CVaR 95% Final Return",
        "Mean Simulated Max Drawdown",
        "Worst Simulated Max Drawdown"
    ]

    monte_carlo_display = monte_carlo_summary.copy()

    monte_carlo_display["Value"] = monte_carlo_display.apply(
        lambda row: format_currency(row["Value"], currency_symbol)
        if row["Metric"] in currency_metrics
        else f"{row['Value']:.2%}"
        if row["Metric"] in percent_metrics
        else row["Value"],
        axis=1
    )

    st.dataframe(
        make_streamlit_safe_dataframe(monte_carlo_display),
        width="stretch",
        hide_index=True
    )


# ============================================================
# TAB 12 - DATA & EXPORT
# ============================================================

with tabs[11]:
    st.subheader("Data & Export")

    st.markdown("### Prices")

    st.dataframe(
        make_streamlit_safe_dataframe(prices.tail(100)),
        width="stretch"
    )

    st.markdown("### Strategy Returns")

    st.dataframe(
        make_streamlit_safe_dataframe(strategy_plus_benchmark_returns.tail(100)),
        width="stretch"
    )

    excel_file = create_excel_export(
        portfolio_name=portfolio_name,
        benchmark_name=benchmark_name,
        selected_strategy_name=selected_strategy_name,
        selected_construction_method=selected_construction_method,
        currency_symbol=currency_symbol,
        prices=prices,
        asset_returns=asset_returns,
        benchmark_returns=benchmark_returns,
        strategy_returns=strategy_returns,
        strategy_plus_benchmark_returns=strategy_plus_benchmark_returns,
        performance_base_100=performance_base_100,
        investment_growth=investment_growth,
        investment_growth_summary=investment_growth_summary,
        drawdowns=drawdowns,
        monthly_returns=monthly_returns,
        metrics_table=metrics_table,
        strategy_weights_table=strategy_weights_table,
        optimization_summary=optimization_summary,
        efficient_frontier=efficient_frontier,
        random_portfolios=random_portfolios,
        frontier_strategy_points=frontier_strategy_points,
        rolling_volatility=rolling_volatility,
        rolling_sharpe=rolling_sharpe,
        monte_carlo_summary=monte_carlo_summary
    )

    st.download_button(
        label="Download Formatted Excel Report",
        data=excel_file,
        file_name=f"{safe_file_name(portfolio_name)}_quantstats_streamlit_report.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "Historical data, efficient frontier, optimization and Monte Carlo simulations are for educational analysis only. "
    "They are not investment advice and do not predict future returns."
)
