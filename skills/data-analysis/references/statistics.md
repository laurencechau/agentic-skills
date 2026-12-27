# Statistics

Use statistics to answer "how sure are we?", not to decorate results.

## Descriptive

- Look at the **distribution** (histogram, box/violin, ECDF) before
  summarizing it.
- Skewed data (revenue, latency, sizes): report median and percentiles
  (p50/p90/p99), not just the mean; consider log scales.
- Always show *n* with rates and averages; a 50% conversion on 4 visitors
  is noise.
- Percent vs percentage points: going from 10% to 12% is +2 pp (+20%).

## Comparing groups

| Question | Approach |
|---|---|
| Difference in means, roughly normal or large n | Welch's t-test: `scipy.stats.ttest_ind(a, b, equal_var=False)` |
| Skewed / ordinal data | Mann–Whitney U: `scipy.stats.mannwhitneyu` |
| Proportions (conversion rates) | two-proportion z-test / `statsmodels.stats.proportion` |
| Categorical association | chi-square: `scipy.stats.chi2_contingency` |
| Any statistic, few assumptions | bootstrap CI: `scipy.stats.bootstrap` |
| Paired measurements (before/after) | paired t-test / Wilcoxon signed-rank |

```python
from scipy import stats
import numpy as np

rng = np.random.default_rng(42)
def median_diff(x, y, axis=-1):
    return np.median(x, axis=axis) - np.median(y, axis=axis)

res = stats.bootstrap((a, b), median_diff, n_resamples=10_000, rng=rng)
print(res.confidence_interval)
```

- Report the **effect size with a confidence interval** ("+3.1 pp, 95% CI
  1.2–5.0"), not only a p-value.
- **Multiple comparisons**: testing many segments/metrics produces false
  positives; correct (`statsmodels.stats.multitest.multipletests`,
  Holm or Benjamini–Hochberg) or treat findings as hypotheses.
- Decide the comparison before looking at the results when possible.

## Correlation and regression

- Scatter plot first; Pearson for linear relationships, Spearman for
  monotonic/ranked; both are sensitive to outliers and range restriction.
- Regression with statsmodels for interpretable coefficients and CIs:
  `smf.ols("revenue ~ price + C(region)", data=df.to_pandas()).fit()`.
  Check residuals; mind multicollinearity and extrapolation.
- scikit-learn for prediction tasks; evaluate on held-out data (time-based
  splits for time series).

## Traps to call out

- **Correlation ≠ causation**: name plausible confounders; causal claims
  need experiments or explicit causal designs.
- **Simpson's paradox**: check whether a trend holds within major segments.
- **Selection / survivorship bias**: who is missing from the data?
- **Regression to the mean**: extreme groups look better/worse next time
  regardless of intervention.
- **Base rates**: a large relative change in a tiny group may be irrelevant.
- **Denominators**: rates must use the right population and time window.
