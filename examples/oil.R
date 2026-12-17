# ----------------------------------------------------------------------
# Random-Walk Forecasting
# Topic: Spurious Forecast Gains and Profits
# Stephen Snudden | https://github.com/SSEconomics/rw-cheatsheet
# ----------------------------------------------------------------------
# Run source("examples/oil.R") from the repository root.
#
# Questions
# 1. How often does the rule get the direction right under a daily random walk?
# 2. How much does the assumed entry price change measured profits?
# 3. Does a midpoint forecast beat the last close?

source("code/rw_benchmarks.R")

# Input settings (change here)
days  <- 21      # Trading days per period
sigma <- 1.00    # Standard deviation of daily price changes
cost  <- 0.10    # Cost to open and close one unit

# **********************************************************************
# 1. Expected results under a daily random walk
# **********************************************************************
cat("\n1. Daily random walk,", days, "trading days\n")
rw_report(rw_calculator(days, sigma, cost))

# Monthly prices. avg = monthly average, eop = last daily price.
for (market in c("wti", "brent")) {
  prices <- read.csv(paste0("examples/", market, ".csv"))

  # ********************************************************************
  # 2. Calculator. Keep the position fixed and change the entry price.
  # ********************************************************************
  # Buy when eop > avg. Sell short when eop < avg. Exit at next month's average.
  cat("\n2.", toupper(market), "- Same trade, two entry prices\n")
  rw_report(rw_trade(prices, cost = cost))

  # ********************************************************************
  # 3. README. Keep the price forecast fixed and change the benchmark.
  # ********************************************************************
  # Replace the midpoint with your forecast made at t for t+1.
  prices$forecast <- (prices$avg + prices$eop) / 2
  sample_data <- align_rw(prices, h = 1)
  cat("\n3.", toupper(market), "- Midpoint forecast\n")
  for (ref in c("avg", "eop")) {
    s <- rw_score(sample_data, reference = ref)
    cat(sprintf("%s   N = %d   Relative MSFE = %.4f   Relative MAE = %.4f   MDA = %.2f%% (%d/%d)\n",
                ref, s$n, s$ratio, s$mae_ratio, 100 * s$mda, s$hits, s$calls))
  }

  # Optional. Trade on the model forecast, or run the one-step regressions.
  # print(rw_trade(prices, cost = cost, forecast = "forecast"))
  # print(rw_diagnostics(prices))
}
