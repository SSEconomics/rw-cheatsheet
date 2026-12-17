# Random-walk benchmarks for period-average prices
# Stephen Snudden | https://github.com/SSEconomics/rw-cheatsheet
# Run source("examples/oil.R") from the repository root. Base R only.
#
# avg is the period average. eop is the last price at the forecast origin.
# The forecast on row t is for the average in t+h. Use levels for trading.

# ----------------------------------------------------------------------
# 1. Calculator. What should we expect if daily prices follow a random walk?
# ----------------------------------------------------------------------
rw_calculator <- function(days = 21, sigma = 1, cost = 0.10) {
  # Independent Gaussian daily changes with mean zero and standard deviation sigma.
  stopifnot(length(days) == 1, is.finite(days), days >= 2, days == floor(days),
            length(sigma) == 1, is.finite(sigma), sigma > 0,
            length(cost) == 1, is.finite(cost), cost >= 0)

  # The gap is known at t. The change from the close to the next average is news.
  n <- days
  var_gap  <- sigma^2 * (n - 1) * (2*n - 1) / (6*n)
  var_news <- sigma^2 * (n + 1) * (2*n + 1) / (6*n)

  # Forecast error from the average = gap + news. From the close = news.
  msfe <- c(avg = var_gap + var_news, eop = var_news)
  mae  <- sqrt(2 * msfe / pi)

  # A backtest using the earlier average credits the trader with the absolute gap.
  share <- var_gap / msfe[["avg"]]
  hit_rate <- 0.5 + asin(sqrt(share)) / pi
  gross <- c(sqrt(2 * var_gap / pi), 0)

  rbind(MSFE = msfe, MAE = mae, Direction_pct = 100 * c(hit_rate, 0.5),
        Gross = gross, Net = gross - cost)
}

# ----------------------------------------------------------------------
# 2. Data. Preserve the timing of the forecast and of the outcome.
# ----------------------------------------------------------------------
period_table <- function(prices, dates, freq = "M", log = FALSE) {
  # Check n and last_date against the trading calendar.
  dates <- as.Date(dates)
  stopifnot(length(dates) > 0, length(prices) == length(dates), !anyNA(dates),
            !is.unsorted(dates, strictly = TRUE), all(is.finite(prices)))
  if (log) {
    stopifnot(all(prices > 0))
    prices <- log(prices)  # Take logs before averaging.
  }

  year <- format(dates, "%Y")
  month <- as.integer(format(dates, "%m"))
  period <- switch(freq,
    M = format(dates, "%Y-%m"),
    Q = paste0(year, "-Q", (month - 1) %/% 3 + 1),
    Y = year,
    stop("Choose M, Q or Y")
  )

  last <- !duplicated(period, fromLast = TRUE)
  groups <- split(prices, period)
  data.frame(period = period[last], avg = unname(vapply(groups, mean, numeric(1))),
             eop = prices[last], n = unname(lengths(groups)), last_date = dates[last])
}

# Convert period labels to consecutive integers to check for omitted periods.
period_index <- function(key) {
  key <- as.character(key)
  year <- as.integer(substr(key, 1, 4))
  if (all(grepl("^[0-9]{4}-(0[1-9]|1[0-2])$", key)))
    return(12 * year + as.integer(substr(key, 6, 7)))
  if (all(grepl("^[0-9]{4}-Q[1-4]$", key)))
    return(4 * year + as.integer(substr(key, 7, 7)))
  if (all(grepl("^[0-9]{4}$", key))) return(year)
  stop("Use YYYY-MM, YYYY-Qn or YYYY")
}

align_rw <- function(x, h = 1) {
  # Match t to t+h before filtering missing model forecasts.
  n <- nrow(x)
  stopifnot(all(c("period", "avg", "eop") %in% names(x)),
            length(h) == 1, h == as.integer(h), h >= 1, h < n,
            all(diff(period_index(x$period)) == 1),
            all(is.finite(x$avg)), all(is.finite(x$eop)))

  origin <- seq_len(n - h)
  data <- x[origin, , drop = FALSE]
  data$target_period <- x$period[origin + h]
  data$target <- x$avg[origin + h]
  data
}

# ----------------------------------------------------------------------
# 3. Trading. Keep one position and change only the assumed entry price.
# ----------------------------------------------------------------------
rw_trade <- function(x, cost = 0.10, forecast = NULL) {
  # Supply the original table. Exit at the next average, one period ahead.
  stopifnot(length(cost) == 1, is.finite(cost), cost >= 0)
  data <- align_rw(x, h = 1)
  signal <- data$eop - data$avg

  # Optional model signal. A named forecast column must be dated by origin.
  if (!is.null(forecast)) {
    stopifnot(length(forecast) == 1, forecast %in% names(data))
    data <- data[!is.na(data[[forecast]]), , drop = FALSE]
    stopifnot(nrow(data) > 0, all(is.finite(data[[forecast]])))
    signal <- data[[forecast]] - data$eop
  }

  position <- sign(signal)
  traded <- position != 0
  evaluate <- function(entry) {
    error <- data$target - entry
    profit <- position[traded] * error[traded]
    # A flat outcome pays costs but gives no directional score.
    calls <- sum(profit != 0)
    hits <- sum(profit > 0)
    gross <- if (length(profit)) mean(profit) else NA_real_

    c(MSFE = mean(error^2), MAE = mean(abs(error)),
      Direction_pct = if (calls > 0) 100 * hits / calls else NA_real_,
      Gross = gross, Net = gross - cost,
      Trades = length(profit), Hits = hits, Calls = calls)
  }
  cbind(avg = evaluate(data$avg), eop = evaluate(data$eop))
}

# Display either comparison, keeping full precision until the last step.
rw_report <- function(results) {
  cat(sprintf("%16s %14s %14s\n", "", "Past average", "Last close"))
  for (name in rownames(results)) {
    count <- name %in% c("Hits", "Calls", "Trades")
    fmt <- if (count) "%-16s %14.0f %14.0f\n" else "%-16s %14.4f %14.4f\n"
    cat(sprintf(fmt, name, results[name, "avg"], results[name, "eop"]))
  }

  avg <- results[, "avg"]
  eop <- results[, "eop"]
  if (avg["MSFE"] > 0 && avg["MAE"] > 0) {
    cat(sprintf("Error reduction from the close   MSFE %.1f%%   MAE %.1f%%\n",
                100 * (1 - eop["MSFE"] / avg["MSFE"]), 100 * (1 - eop["MAE"] / avg["MAE"])))
  }
  cat(sprintf("Past average minus close   Direction %+.1f pp   Gross profit %+.2f\n",
              avg["Direction_pct"] - eop["Direction_pct"], avg["Gross"] - eop["Gross"]))
}

# ----------------------------------------------------------------------
# 4. Forecast evaluation. Hold the model forecast fixed across benchmarks.
# ----------------------------------------------------------------------
rw_score <- function(a, forecast = "forecast", reference = "eop") {
  stopifnot(length(reference) == 1, reference %in% c("avg", "eop"),
            length(forecast) == 1, all(c(forecast, "target", reference) %in% names(a)))

  # Compare the model and benchmark on exactly the same dates.
  matched <- complete.cases(a[[forecast]], a[[reference]], a$target)
  stopifnot(any(matched), all(is.finite(a[[forecast]][matched])))
  model <- a[[forecast]][matched]
  base <- a[[reference]][matched]
  target <- a$target[matched]

  error <- target - model
  change <- target - base
  msfe <- mean(error^2)
  mae <- mean(abs(error))
  base_msfe <- mean(change^2)
  base_mae <- mean(abs(change))

  # Both changes start at the chosen reference price.
  prediction <- model - base
  keep <- prediction != 0 & change != 0
  calls <- sum(keep)
  hits <- sum(sign(prediction[keep]) == sign(change[keep]))

  list(n = sum(matched), msfe = msfe, reference_msfe = base_msfe,
       ratio = if (base_msfe > 0) msfe / base_msfe else NA_real_,
       mae = mae, reference_mae = base_mae,
       mae_ratio = if (base_mae > 0) mae / base_mae else NA_real_,
       hits = hits, calls = calls, mda = if (calls > 0) hits / calls else NA_real_)
}

# ----------------------------------------------------------------------
# 5. One-step diagnostics. Test the restrictions in Section 7.
# ----------------------------------------------------------------------
rw_diagnostics <- function(x, log = FALSE) {
  # With log = TRUE, supply averages of log prices and log closes.
  data <- align_rw(x)
  if (!log) stopifnot(all(data$avg != 0), all(data$eop != 0))
  change <- function(price, base) if (log) price - base else price / base - 1
  lag_one <- function(series) c(NA, head(series, -1))

  g <- change(data$target, data$avg)
  gap <- change(data$eop, data$avg)
  z <- change(data$target, data$eop)
  sample <- data.frame(g, gap, lag_g = lag_one(g), z, lag_z = lag_one(z))[-1, ]

  # The regression on lagged growth alone is descriptive.
  list(naive = rw_regression(sample, "g", "lag_g"),
       gap = rw_regression(sample, "g", c("gap", "lag_g"), c(0, 1, 0)),
       relative = rw_regression(sample, "z", "lag_z", c(0, 0)))
}

# OLS estimates and an HC1 Wald test of all coefficients when requested.
rw_regression <- function(data, outcome, predictors, null = NULL) {
  y <- data[[outcome]]
  X <- cbind(constant = 1, as.matrix(data[, predictors, drop = FALSE]))
  n <- nrow(X)
  k <- ncol(X)
  stopifnot(n > k, qr(X)$rank == k)

  beta <- qr.solve(X, y)
  if (is.null(null)) return(list(coef = beta))

  residuals <- drop(y - X %*% beta)
  inverse <- solve(crossprod(X))
  covariance <- n / (n - k) * inverse %*% crossprod(X * residuals) %*% inverse
  difference <- beta - null
  wald <- sum(difference * solve(covariance, difference))
  list(coef = beta, wald = wald, p_value = pchisq(wald, k, lower.tail = FALSE))
}
