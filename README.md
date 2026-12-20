# Random-Walk Forecasting: A Cheat Sheet

[![Zenodo DOI for all versions](https://zenodo.org/badge/DOI/10.5281/zenodo.25465620.svg)](https://doi.org/10.5281/zenodo.25465620)

[Calculator](https://sseconomics.github.io/rw-cheatsheet/) · [Two-page PDF](Random-Walk-Cheat-Sheet.pdf) · [Stata](examples/oil.do) · [R](examples/oil.R) · [Python](examples/oil.py)

The averaging trap keeps coming back. It is tempting to read a statistically significant result as a new discovery, yet averaging alone can make a daily random walk look predictable ([Working, 1960](https://doi.org/10.2307/1907574)). When you need to forecast the monthly average, **use the last daily price as the benchmark** ([Ellwanger & Snudden, 2023](https://doi.org/10.1016/j.jbankfin.2023.106962)).

## 1. Daily prices and point-sampled returns

Let $`P_d`$ be the price at the end of day $`d`$. Under a **driftless random walk (RW) in price levels**,

```math
P_{d+1}=P_d+\varepsilon_{d+1}, \qquad E[\varepsilon_{d+1}\mid\mathcal F_d]=0.
```

| Daily target | RW forecast | Forecast error |
|---|---|---|
| Level $`P_{d+1}`$ | $`P_d`$ | $`P_{d+1}-P_d`$ |
| Exact return $`g_{d+1}=P_{d+1}/P_d-1`$ | $`0`$ | $`g_{d+1}`$ |
| Log return $`r_{d+1}=\ln P_{d+1}-\ln P_d`$ | $`0`$ under a **log-price RW** | $`r_{d+1}`$ |

The same rules apply to end-of-month (EOM) observations. A driftless RW in levels does not generally imply zero expected log returns.

## 2. What should I forecast and evaluate?

| Application | Forecast target | Evaluate |
|---|---|---|
| Financial returns | Returns between two trading dates | Errors in point-sampled returns |
| Economic costs or revenues tied to an average | Period-average price | Errors in the average level |
| Model estimated using growth rates | Reconstructed period-average price | Errors in the average level |

- For financial returns
  - **Use the economically relevant price or payoff series** (e.g., account for dividends or futures rolls where appropriate).
  - **Better to evaluate profitability rather than error** using a trading strategy net of transaction costs and report directional accuracy, including positive/negative and extreme/non-extreme movements ([Arain & Snudden, 2026](https://doi.org/10.1002/for.70077)).

> [!WARNING]
> **A month-end signal comes too late to trade at the month’s average.** Using that average as the entry price can turn a loss into a [spurious profit](https://sseconomics.github.io/rw-cheatsheet/).

## 3. Monthly averages: forecast levels

Let $`\bar P_t`$ be the average daily price in month $`t`$ and $`P_t^{EOM}`$ the last daily price. Each future daily price has the same conditional mean. Averaging those forecasts gives the RW forecast of next month’s average ([Ellwanger & Snudden, 2023](https://doi.org/10.1016/j.jbankfin.2023.106962)).

```math
\boxed{\widehat{\bar P}_{t+1\mid t}^{RW}=P_t^{EOM}}
\qquad
e_{t+1}^{RW}=\bar P_{t+1}-P_t^{EOM}.
```

> [!WARNING]
> Carrying forward the previous average creates a **straw-man benchmark**. Part of its forecast error is **predictable by construction** because you already know the gap between the close and the average.

**Example.** This month’s average is 95 and the last close is 100. Forecast **100** for next month’s average.

Use the last price available at the forecast origin. Monthly averages alone cannot recover it.

## 4. Monthly averages: growth-rate transformations

Even under the daily RW, expected growth between averages is **5.26%** in this example, since $`100/95-1\approx0.0526`$ ([Ellwanger & Snudden, 2023](https://doi.org/10.1016/j.jbankfin.2023.106962)).

| Growth target | RW forecast | Forecast error |
|---|---|---|
| $`g_{t+1}^{AA}=\bar P_{t+1}/\bar P_t-1`$ | $`P_t^{EOM}/\bar P_t-1`$ | $`(\bar P_{t+1}-P_t^{EOM})/\bar P_t`$ |
| $`r_{t+1}^{AA}=\ln(\bar P_{t+1}/\bar P_t)`$ | $`\ln(P_t^{EOM}/\bar P_t)`$ | $`\ln(\bar P_{t+1}/P_t^{EOM})`$ |
| $`z_{t+1}=\bar P_{t+1}/P_t^{EOM}-1`$ | $`0`$ | $`z_{t+1}`$ |

> [!WARNING]
> **A flat price can still produce a rising average.** Forecasting zero growth from 95 ignores the close of 100. The zero-growth benchmark applies when you measure from the close.

The log row gives the exact conditional mean under a log-price RW with geometric averages. For arithmetic averages it is a first-order approximation.

For a growth regression, **measure growth from the last close** and convert the forecast back to a level before evaluation ([Benmoussa, Ellwanger & Snudden, 2026](https://doi.org/10.1016/j.ijforecast.2025.02.009)).

```math
\boxed{\widehat z_{t+1\mid t}^{RW}=0}
\qquad
\widehat{\bar P}_{t+1\mid t}=P_t^{EOM}(1+\widehat z_{t+1\mid t}).
```

### Multi-step horizons

At any horizon $`h\geq1`$, forecast $`\bar P_{t+h}`$ with $`P_t^{EOM}`$. Cumulative growth from $`\bar P_t`$ still has forecast $`P_t^{EOM}/\bar P_t-1`$. For **month-over-month log growth** under the log convention above, the EOM gap enters only at $`h=1`$. At $`h\geq2`$ the forecast is zero.

## 5. Directional accuracy: compare against the same last daily price

For a model forecasting the monthly average, compare the predicted and realized changes from the same close ([McCarthy & Snudden, 2026](https://doi.org/10.1080/00036846.2025.2564464)).

```math
\mathrm{sgn}(\widehat{\bar P}_{t+h\mid t}-P_t^{EOM})
\quad\text{and}\quad
\mathrm{sgn}(\bar P_{t+h}-P_t^{EOM}).
```

A forecast equal to the close makes no up or down call. Exclude ties and report the number scored. With independent, symmetric, continuous daily changes, a call made at month-end has a 50% chance of being right from the close.

**One forecast, two comparisons.** Forecast next month’s average WTI price with the midpoint $`(\bar P_t+P_t^{EOM})/2`$. Keep the same 490 forecasts and realizations.

| Reference price | Relative MSFE | Direction correct |
|---|---:|---:|
| Previous average | 0.722 | 72.0% |
| Last close | **1.198** | **46.7%** |

Relative MSFE divides the model’s mean squared forecast error by the benchmark’s on the same dates. A ratio below one favors the model.

> [!WARNING]
> **The wrong starting price can inflate directional accuracy.** Here, changing the reference price cuts accuracy from 72.0% to 46.7% without changing a single forecast.

[Reproduce the example](examples/README.md) · [WTI data v2026.12](https://github.com/SSEconomics/backcasted-crude-oil-prices/releases/tag/v2026.12) · February 1986 to November 2026 target months

## 6. Estimating forecasts of averages

Averaging can induce serial correlation in price changes ([Working, 1960](https://doi.org/10.2307/1907574)). Other predictors can inherit this apparent predictability ([Conlon, Cotter & Eyiah-Donkor, 2022](https://doi.org/10.1016/j.jbankfin.2021.106331)).

Sampling only the last day can discard useful information about earlier days. When daily dynamics matter, consider BUMIDAS ([Lee & Snudden, 2026](https://doi.org/10.2139/ssrn.5312038)) or forecast the daily prices and average those forecasts ([Benmoussa, Ellwanger & Snudden, 2026](https://doi.org/10.1016/j.ijforecast.2025.02.009)).

## 7. Common mistakes: what’s wrong with these equations?

For the numerical examples, assume $`n=21`$ observations per month and independent Gaussian daily price changes with zero mean and constant variance. [Vary the number of days](https://sseconomics.github.io/rw-cheatsheet/#averaging) or [verify the results](code/verify.py).

**1. Carrying forward the monthly average** $`\widehat{\bar P}_{t+1\mid t}=\bar P_t`$

This assumes a RW in the averages. Under the daily RW, using the last close reduces one-step MSFE by **46.4%** and mean absolute error (MAE) by **26.8%** relative to the previous average.

```math
\frac{\mathrm{MSFE}_{EOM}}{\mathrm{MSFE}_{\bar P}}=\frac{(n+1)(2n+1)}{2(2n^2+1)}\approx0.536.
```

**2. Forecasting zero growth between averages** $`\widehat g_{t+1\mid t}^{AA}=0`$

This repeats mistake 1 in percentage terms. The forecast for average-to-average growth is the known gap $`P_t^{EOM}/\bar P_t-1`$. Zero is the benchmark for $`z_{t+1}`$.

**3. Carrying forward the last log return** $`\widehat r_{t+1\mid t}=r_t`$

This assumes a RW in returns. A driftless RW in log prices implies a forecast of **zero**. Repeating the last return **doubles MSFE** when successive log returns are independent with equal variance and zero mean.

**4. Measuring direction from the previous average** $`\mathrm{sgn}(\bar P_{t+1}-\bar P_t)`$

The midpoint forecast in Section 5 gets **73.9%** of directions right from the previous average and **50%** from the close under the stated assumptions ([McCarthy & Snudden, 2026](https://doi.org/10.1080/00036846.2025.2564464)).

**5. Rejecting the daily RW because lagged average growth is significant**

```math
g_{t+1}^{AA}=\alpha+\beta g_t^{AA}+u_{t+1}.
```

> [!WARNING]
> **A significant lag can be an artifact of averaging.** Before rejecting the daily RW, check whether lagged growth still helps once you include the month-end gap.

Even with independent daily changes, consecutive changes in monthly averages have a correlation of about **0.25** ([Working, 1960](https://doi.org/10.2307/1907574)). The exact expression $`(n^2-1)/[2(2n^2+1)]`$ applies to differences. Percentage growth rates have varying denominators.

Under the daily RW, the EOM gap predicts growth one-for-one and lagged growth adds nothing. **Test these restrictions jointly** ([Ellwanger & Snudden, 2023](https://doi.org/10.1016/j.jbankfin.2023.106962)).

```math
g_{t+1}^{AA}=\alpha+\beta_1\left(\frac{P_t^{EOM}}{\bar P_t}-1\right)+\beta_2 g_t^{AA}+u_{t+1},
\qquad H_0:(\alpha,\beta_1,\beta_2)=(0,1,0).
```

Alternatively, model growth relative to the close ([Benmoussa, Ellwanger & Snudden, 2026](https://doi.org/10.1016/j.ijforecast.2025.02.009)).

```math
z_{t+1}=\alpha+\beta z_t+u_{t+1},\qquad H_0:(\alpha,\beta)=(0,0).
```

[Run these diagnostics in Stata, R or Python](examples/README.md#one-step-diagnostics).

### References

- [Arain & Snudden (2026)](https://doi.org/10.1002/for.70077), *Journal of Forecasting*, 45(3), 1245–1260.
- [Benmoussa, Ellwanger & Snudden (2026)](https://doi.org/10.1016/j.ijforecast.2025.02.009), *International Journal of Forecasting*, 42(1), 281–295.
- [Conlon, Cotter & Eyiah-Donkor (2022)](https://doi.org/10.1016/j.jbankfin.2021.106331), *Journal of Banking & Finance*, 134, 106331.
- [Ellwanger & Snudden (2023)](https://doi.org/10.1016/j.jbankfin.2023.106962), *Journal of Banking & Finance*, 154, 106962.
- [Lee & Snudden (2026)](https://doi.org/10.2139/ssrn.5312038), working paper, SSRN.
- [McCarthy & Snudden (2026)](https://doi.org/10.1080/00036846.2025.2564464), *Applied Economics*, 58(51), 11276–11291.
- [Working (1960)](https://doi.org/10.2307/1907574), *Econometrica*, 28(4), 916–918.

Stephen Snudden (2026). *Random-Walk Forecasting: A Cheat Sheet* ([v1.0.1](https://github.com/SSEconomics/rw-cheatsheet/releases/tag/v1.0.1)) [Computer software]. Zenodo. <https://doi.org/10.5281/zenodo.25465621> · [Citation file](CITATION.cff) · [License](LICENSE)
