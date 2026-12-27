# Validation: is it real?

## Contents

1. Why most backtests are false positives
2. Counting trials
3. Deflated Sharpe ratio
4. Probability of backtest overfitting (CSCV)
5. Time-series cross-validation: purging and embargo
6. Walk-forward evaluation
7. Robustness checks
8. Leakage tests
9. Holdout discipline
10. Verdict levels

---

## 1. Why most backtests are false positives

If you test N independent strategies with zero true edge, the best one's
Sharpe grows roughly like √(2 ln N) standard errors. With enough variants,
an impressive in-sample Sharpe is *expected* from noise. Significance
therefore depends on how many things were tried, not only on the winner's
statistics. Harvey, Liu & Zhu (2016) argue new factors need |t| > 3.0
rather than 2.0 for exactly this reason.

## 2. Counting trials

- Log every variant: parameter grids, universes, horizons, neutralizations,
  cost assumptions, and the ones abandoned after a glance.
- `n_trials` = number of meaningfully different configurations evaluated
  on the same data. Correlated variants count less than independent ones;
  when unsure, count them (conservative).
- Keep the per-trial Sharpe ratios: their variance is an input to the
  deflated Sharpe ratio.

## 3. Deflated Sharpe ratio

Bailey & López de Prado (2014). The probability that the observed Sharpe
exceeds what the best of `n_trials` zero-edge strategies would produce,
adjusting for sample length, skewness and kurtosis:

```
SR0 = sqrt(V[SR_trials]) * ((1 - γ) Φ⁻¹(1 - 1/N) + γ Φ⁻¹(1 - 1/(N e)))
DSR = Φ( (SR - SR0) * sqrt(T - 1) / sqrt(1 - skew * SR + (kurt - 1)/4 * SR²) )
```

with Sharpe ratios in **per-period** units (not annualized), T the number
of return observations, γ ≈ 0.5772 (Euler–Mascheroni), and kurt the
non-excess kurtosis. Use `quant_stats.deflated_sharpe_ratio`. Treat DSR <
0.95 as "not established".

## 4. Probability of backtest overfitting (CSCV)

Bailey, Borwein, López de Prado & Zhu (2017). Split the trial-returns
matrix (T periods × N variants) into S time blocks; for every combination
of S/2 blocks as in-sample, pick the best in-sample variant and record its
out-of-sample rank. PBO = share of combinations where that variant ranks
below the median out of sample. PBO > 0.5 means the selection process is
worse than random. Use `quant_stats.probability_of_backtest_overfitting`.

## 5. Time-series cross-validation: purging and embargo

Random K-fold leaks future information in financial data because labels
overlap in time (a 5-day forward return spans 5 days) and features are
autocorrelated.

- **Split by time**, never by shuffling rows.
- **Purge** training samples whose label windows overlap the test period.
- **Embargo** a gap after each test period (≥ label horizon) before
  training samples resume.
- For cross-sectional panels, split by timestamp so the same date never
  appears in both train and test.

(López de Prado, *Advances in Financial Machine Learning*, ch. 7.)

## 6. Walk-forward evaluation

Fit on a rolling (or expanding) window, evaluate on the next period, roll
forward; concatenate the out-of-sample periods for the performance
estimate. Use it whenever anything is fitted (weights, thresholds, model
parameters). Keep window lengths and refit frequency fixed in advance —
tuning them is another trial.

## 7. Robustness checks

Run and report:

- **Parameter stability**: performance over a neighbourhood of parameters
  (heatmap); a sharp isolated peak is overfit.
- **Sub-periods**: by year and by regime (bull/bear, high/low volatility;
  crypto: pre/post 2022, around major events).
- **Sub-universes**: large vs small, liquid vs illiquid, by sector/chain,
  by exchange.
- **Costs**: 2× and 3× the base cost assumption; delayed execution by one
  bar.
- **Concentration**: PnL share from top 5 assets and top 10 days; results
  driven by a few names or days are fragile.
- **Placebo**: shuffle the signal cross-sectionally per timestamp, or
  shift it into the future/past; the edge must disappear.

## 8. Leakage tests

- Recompute the signal with all data after *t* deleted (or randomized) and
  confirm values at *t* don't change.
- Check that feature availability timestamps ≤ decision timestamps for
  every row (assert it in code).
- Suspiciously high IC (> 0.1 daily cross-sectional), Sharpe > 3 for a
  simple daily signal, or near-zero drawdowns are leakage until proven
  otherwise.

## 9. Holdout discipline

Reserve the most recent period (e.g. last 12–20%) before research starts.
Evaluate on it once, at the end, with everything frozen. If you go back and
change things after looking, it's no longer a holdout — say so and count
the trials.

## 10. Verdict levels

| Verdict | Meaning |
|---|---|
| Reject | No information, or no edge after realistic costs, or fails robustness |
| Inconclusive | Too little data / too few independent periods; state what would settle it |
| Promising | Significant after trial adjustment, robust, positive net of costs in-sample/walk-forward |
| Ready for paper trading | Also passes the one-time holdout and capacity checks |

Live paper trading is the final out-of-sample test; compare realized vs
expected IC, slippage and turnover before allocating capital.
