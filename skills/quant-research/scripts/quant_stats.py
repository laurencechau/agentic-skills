# /// script
# requires-python = ">=3.14"
# dependencies = ["numpy", "polars", "scipy"]
# ///
"""Statistics for alpha research that are easy to get subtly wrong.

Import the functions (copy this file into the project, or add its directory
to the path) or run it directly to execute the self-test:

    uv run quant_stats.py

Conventions: panels are long polars DataFrames with one row per
(timestamp, asset); Sharpe ratios are per period unless a function says
otherwise.
"""

import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt
import polars as pl
from scipy import stats

type FloatArray = npt.NDArray[np.float64]

EULER_GAMMA = 0.5772156649015329


# --- Panel helpers --------------------------------------------------------------


def forward_returns(
    df: pl.DataFrame,
    horizons: Sequence[int],
    *,
    price: str = "close",
    asset: str = "asset",
    ts: str = "ts",
) -> pl.DataFrame:
    """Add `fwd_ret_{h}` columns: return from this row's price to h rows later, per asset.

    These are labels for evaluation only. Never use them as signal inputs.
    """
    return df.sort(asset, ts).with_columns(
        (pl.col(price).shift(-h).over(asset) / pl.col(price) - 1).alias(f"fwd_ret_{h}")
        for h in horizons
    )


def rank_ic(
    df: pl.DataFrame,
    signal: str,
    target: str,
    *,
    ts: str = "ts",
    min_assets: int = 20,
) -> pl.DataFrame:
    """Per-timestamp Spearman correlation between signal and target, with cross-section size."""
    return (
        df.drop_nulls([signal, target])
        .group_by(ts)
        .agg(ic=pl.corr(signal, target, method="spearman"), n=pl.len())
        .filter(pl.col("n") >= min_assets)
        .drop_nans("ic")
        .sort(ts)
    )


def quantile_returns(
    df: pl.DataFrame,
    signal: str,
    target: str,
    *,
    q: int = 5,
    ts: str = "ts",
    min_assets: int = 20,
) -> pl.DataFrame:
    """Mean target per signal quantile (0 = lowest) per timestamp."""
    ranked = (
        df.drop_nulls([signal, target])
        .with_columns(n=pl.len().over(ts))
        .filter(pl.col("n") >= min_assets)
    )
    bucket = ((pl.col(signal).rank("ordinal").over(ts) - 1) * q // pl.col("n")).cast(pl.Int32)
    return (
        ranked.with_columns(quantile=bucket)
        .group_by(ts, "quantile")
        .agg(mean_ret=pl.col(target).mean(), n=pl.len())
        .sort(ts, "quantile")
    )


# --- Significance ----------------------------------------------------------------


def newey_west_tstat(x: Sequence[float] | FloatArray, lags: int) -> float:
    """t-statistic of the mean of x with a Newey-West (Bartlett) long-run variance.

    Use lags >= horizon - 1 for overlapping forward returns.
    """
    arr = np.asarray(x, dtype=np.float64)
    arr = arr[~np.isnan(arr)]
    n = arr.size
    if n < 2:
        return math.nan
    centered = arr - arr.mean()
    long_run_var = centered @ centered / n
    for lag in range(1, min(lags, n - 1) + 1):
        weight = 1 - lag / (lags + 1)
        long_run_var += 2 * weight * (centered[lag:] @ centered[:-lag]) / n
    if long_run_var <= 0:
        return math.nan
    return float(arr.mean() / math.sqrt(long_run_var / n))


@dataclass(frozen=True, slots=True)
class ICSummary:
    mean_ic: float
    std_ic: float
    icir: float
    hit_rate: float
    t_stat: float
    n_periods: int


def ic_summary(ic: pl.DataFrame, *, overlap: int = 1, column: str = "ic") -> ICSummary:
    """Summarize an IC time series; `overlap` is the forward-return horizon in periods."""
    values = ic[column].drop_nulls().to_numpy().astype(np.float64)
    std = float(values.std(ddof=1)) if values.size > 1 else math.nan
    mean = float(values.mean()) if values.size else math.nan
    return ICSummary(
        mean_ic=mean,
        std_ic=std,
        icir=mean / std if std and std > 0 else math.nan,
        hit_rate=float((values > 0).mean()) if values.size else math.nan,
        t_stat=newey_west_tstat(values, lags=max(overlap - 1, 0)),
        n_periods=int(values.size),
    )


@dataclass(frozen=True, slots=True)
class DeflatedSharpe:
    sharpe: float  # per period
    sharpe_threshold: float  # expected max Sharpe of n_trials zero-edge trials, per period
    dsr: float  # probability the true Sharpe exceeds the threshold
    n_obs: int


def deflated_sharpe_ratio(
    returns: Sequence[float] | FloatArray,
    *,
    n_trials: int,
    var_trial_sharpes: float,
) -> DeflatedSharpe:
    """Deflated Sharpe ratio (Bailey & Lopez de Prado, 2014).

    `returns` are the per-period returns of the selected strategy;
    `var_trial_sharpes` is the variance of the per-period Sharpe ratios of all
    trials tried (same frequency). With n_trials == 1 this reduces to the
    probabilistic Sharpe ratio against zero.
    """
    r = np.asarray(returns, dtype=np.float64)
    r = r[~np.isnan(r)]
    n = r.size
    sr = float(r.mean() / r.std(ddof=1))
    skew = float(stats.skew(r))
    kurt = float(stats.kurtosis(r, fisher=False))
    if n_trials > 1:
        z1 = float(stats.norm.ppf(1 - 1 / n_trials))
        z2 = float(stats.norm.ppf(1 - 1 / (n_trials * math.e)))
        sr0 = math.sqrt(var_trial_sharpes) * ((1 - EULER_GAMMA) * z1 + EULER_GAMMA * z2)
    else:
        sr0 = 0.0
    denom = math.sqrt(max(1 - skew * sr + (kurt - 1) / 4 * sr**2, 1e-12))
    dsr = float(stats.norm.cdf((sr - sr0) * math.sqrt(n - 1) / denom))
    return DeflatedSharpe(sharpe=sr, sharpe_threshold=sr0, dsr=dsr, n_obs=n)


def probability_of_backtest_overfitting(trial_returns: FloatArray, *, n_splits: int = 16) -> float:
    """PBO via combinatorially symmetric cross-validation (Bailey et al., 2017).

    `trial_returns` is a (periods x trials) matrix of per-period returns for
    every variant tried. Returns the share of in-sample/out-of-sample splits
    where the in-sample winner ranks below the out-of-sample median.
    """
    if n_splits % 2:
        raise ValueError(f"n_splits must be even, got {n_splits}")
    blocks = np.array_split(np.asarray(trial_returns, dtype=np.float64), n_splits, axis=0)
    n_trials = blocks[0].shape[1]

    def sharpe(m: FloatArray) -> FloatArray:
        return m.mean(axis=0) / m.std(axis=0, ddof=1)

    logits = []
    for in_idx in itertools.combinations(range(n_splits), n_splits // 2):
        out_idx = [i for i in range(n_splits) if i not in in_idx]
        in_sharpe = sharpe(np.vstack([blocks[i] for i in in_idx]))
        out_sharpe = sharpe(np.vstack([blocks[i] for i in out_idx]))
        best = int(np.argmax(in_sharpe))
        omega = stats.rankdata(out_sharpe)[best] / (n_trials + 1)
        logits.append(math.log(omega / (1 - omega)))
    return float(np.mean(np.asarray(logits) <= 0))


# --- Conventions -------------------------------------------------------------------

_PERIODS_PER_DAY = {"1d": 1, "4h": 6, "1h": 24, "15m": 96, "5m": 288, "1m": 1440}


def annualization_factor(freq: str, market: Literal["crypto", "equities"]) -> float:
    """Periods per year: crypto trades 24/7 (365 days), equities 252 days x 6.5 hours."""
    if freq not in _PERIODS_PER_DAY:
        raise ValueError(f"unsupported freq {freq!r}; expected one of {sorted(_PERIODS_PER_DAY)}")
    if market == "crypto":
        return 365.0 * _PERIODS_PER_DAY[freq]
    if freq == "1d":
        return 252.0
    return 252.0 * 6.5 * _PERIODS_PER_DAY[freq] / 24


# --- Self-test -----------------------------------------------------------------------


def _self_test() -> None:
    rng = np.random.default_rng(0)

    # Panel with a planted signal: IC around 0.05.
    n_days, n_assets = 500, 100
    signal = rng.standard_normal((n_days, n_assets))
    noise = rng.standard_normal((n_days, n_assets))
    fwd = 0.05 * signal + noise
    panel = pl.DataFrame(
        {
            "ts": np.repeat(np.arange(n_days), n_assets),
            "asset": np.tile(np.arange(n_assets), n_days),
            "signal": signal.ravel(),
            "fwd_ret_1": fwd.ravel(),
        }
    )
    summary = ic_summary(rank_ic(panel, "signal", "fwd_ret_1"))
    assert 0.03 < summary.mean_ic < 0.07, summary
    assert summary.t_stat > 5, summary
    q = (
        quantile_returns(panel, "signal", "fwd_ret_1")
        .group_by("quantile")
        .agg(pl.col("mean_ret").mean())
        .sort("quantile")
    )
    means = q["mean_ret"].to_numpy()
    monotonicity = stats.spearmanr(np.arange(means.size), means).statistic
    assert means[-1] > means[0] and monotonicity >= 0.8, q

    # forward_returns: labels shift backwards in time per asset.
    prices = pl.DataFrame(
        {
            "ts": [0, 1, 2, 0, 1, 2],
            "asset": ["a"] * 3 + ["b"] * 3,
            "close": [1.0, 2.0, 4.0, 10.0, 5.0, 5.0],
        }
    )
    fr = forward_returns(prices, [1])
    assert fr["fwd_ret_1"].to_list()[:3] == [1.0, 1.0, None]

    # Newey-West: equals the plain t-stat without lags (up to ddof), larger SE with autocorrelation.
    iid = rng.standard_normal(2000) + 0.05
    plain = iid.mean() / (iid.std(ddof=0) / math.sqrt(iid.size))
    assert abs(newey_west_tstat(iid, 0) - plain) < 1e-9
    overlapping = np.convolve(rng.standard_normal(2000), np.ones(5) / 5, mode="valid") + 0.02
    assert abs(newey_west_tstat(overlapping, 4)) < abs(newey_west_tstat(overlapping, 0))

    # Deflated Sharpe: the best of 200 noise strategies passes a naive test, not the deflated one;
    # a clear genuine edge (per-period Sharpe 0.3) passes both.
    trials = rng.standard_normal((750, 200)) * 0.01
    sharpes = trials.mean(axis=0) / trials.std(axis=0, ddof=1)
    var_sharpes = float(sharpes.var(ddof=1))
    best = trials[:, int(np.argmax(sharpes))]
    naive = deflated_sharpe_ratio(best, n_trials=1, var_trial_sharpes=0.0)
    deflated = deflated_sharpe_ratio(best, n_trials=200, var_trial_sharpes=var_sharpes)
    assert naive.dsr > 0.95 and deflated.dsr < 0.95, (naive, deflated)
    real = rng.standard_normal(750) * 0.01 + 0.003
    assert deflated_sharpe_ratio(real, n_trials=200, var_trial_sharpes=var_sharpes).dsr > 0.95

    # PBO: on pure noise it varies a lot per draw but averages ~0.5; a real edge -> ~0.
    pbo_noise = float(
        np.mean(
            [
                probability_of_backtest_overfitting(trials[:, i : i + 40], n_splits=10)
                for i in range(0, 200, 40)
            ]
        )
    )
    edge = trials[:, :50].copy()
    edge[:, 0] += 0.004
    pbo_edge = probability_of_backtest_overfitting(edge, n_splits=10)
    assert 0.25 < pbo_noise < 0.75 and pbo_edge < 0.1, (pbo_noise, pbo_edge)

    assert annualization_factor("1d", "crypto") == 365
    assert annualization_factor("1d", "equities") == 252
    assert annualization_factor("1h", "crypto") == 8760

    print(
        f"ok  IC={summary.mean_ic:.3f} t={summary.t_stat:.1f}  "
        f"best-of-200 noise: PSR={naive.dsr:.2f} DSR={deflated.dsr:.2f}  "
        f"PBO noise={pbo_noise:.2f} edge={pbo_edge:.2f}"
    )


if __name__ == "__main__":
    _self_test()
