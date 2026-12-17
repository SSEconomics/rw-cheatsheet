source("code/rw_benchmarks.R")

check <- function(actual, expected) {
  stopifnot(length(actual) == length(expected), all(abs(actual - expected) < 1e-8))
}

# One-step regressions and forecast alignment
for (market in c("wti","brent")) {
  x <- read.csv(paste0("examples/",market,".csv"))
  x$forecast <- (x$avg+x$eop)/2
  a <- align_rw(x)
  s <- rw_score(a)
  old <- rw_score(a,reference="avg")
  if (market=="wti") {
    stopifnot(s$n==490, abs(s$ratio-1.19759458604)<1e-9, s$hits==229, s$calls==490,
              abs(old$ratio-.72190127096)<1e-9, old$hits==353,old$calls==490)
    d <- rw_diagnostics(x)
    stopifnot(abs(d$gap$p_value-.06484129371339)<1e-8,
              abs(d$relative$p_value-.014387721344)<1e-8)
  } else {
    stopifnot(s$n==473, abs(s$ratio-1.16268902650)<1e-9, s$hits==200, s$calls==469,
              abs(old$ratio-.74142356245)<1e-9, old$hits==348, old$calls==471)
  }
  stopifnot(is.na(rw_score(a,"eop")$mda), rw_score(a,"eop")$ratio==1)
  stopifnot(inherits(try(align_rw(x[-3,]), silent=TRUE), "try-error"))
  for (h in c(1,3,12)) {
    a <- align_rw(x,h=h)
    stopifnot(all(a$target==tail(x$avg,-h)))
  }
}
p <- c(90,100,99,103)
dates <- c("2020-01-02","2020-01-31","2020-02-03","2020-02-28")
x <- period_table(p,dates)
stopifnot(all(x$avg==c(95,101)), all(x$eop==c(100,103)),
          abs(period_table(p,dates,log=TRUE)$avg[1]-log(9000)/2)<1e-10)
stopifnot(inherits(try(period_table(-p,dates,log=TRUE),silent=TRUE),"try-error"))

# Check the expected results independently using daily innovation weights.
for (n in 2:252) {
  expected <- rw_calculator(days = n, sigma = 1.70, cost = 0.23)
  gap <- sum((1.70 * seq_len(n - 1) / n)^2)
  news <- gap + 1.70^2
  msfe <- c(gap + news, news)
  check(expected["MSFE", ], msfe)
  check(expected["MAE", ], sqrt(2 * msfe / pi))
  check(expected["Direction_pct", ], c(50 + 100 * atan(sqrt(gap / news)) / pi, 50))
  check(expected["Gross", ], c(sqrt(2 * gap / pi), 0))
  check(expected["Net", ], expected["Gross", ] - 0.23)
}

# Test the calculator and midpoint examples on both markets.
for (market in c("wti", "brent")) {
  x <- read.csv(paste0("examples/", market, ".csv"))
  x$forecast <- (x$avg + x$eop) / 2
  trades <- rw_trade(x)
  if (market == "wti") {
    check(trades["Hits", ], c(353, 261))
    check(trades["Calls", ], c(490, 490))
    check(trades["Gross", ], c(2.227774489796, 0.368815306122))
  } else {
    check(trades["Hits", ], c(348, 269))
    check(trades["Calls", ], c(471, 469))
    check(trades["Gross", ], c(2.384156303715, 0.447850571231))
  }
  check(trades["Net", ], trades["Gross", ] - 0.10)
  model <- rw_trade(x, forecast = "forecast")
  check(model["Gross", ], -trades["Gross", ])
  for (ref in c("avg", "eop")) {
    s <- rw_score(align_rw(x), reference = ref)
    check(s$reference_mae, trades["MAE", ref])
    check(s$reference_msfe, trades["MSFE", ref])
    check(s$mae_ratio, s$mae / s$reference_mae)
  }
}

# A flat outcome still pays costs. A zero signal has no position.
x <- data.frame(period = sprintf("2020-%02d", 1:4), avg = c(95, 99, 101, 100),
                eop = c(100, 101, 101, 100), forecast = c(102, NA, 101, 100))
trades <- rw_trade(x)
check(trades["Trades", ], c(2, 2))
check(trades["Calls", ], c(2, 1))
check(trades["Gross", ], c(3, -0.5))
check(trades["Net", ], c(2.9, -0.6))
check(rw_trade(x, forecast = "forecast")["Gross", ], c(4, -1))
stopifnot(rw_score(align_rw(x))$n == 2)
x$eop <- x$avg
stopifnot(all(is.na(rw_trade(x)[c("Gross", "Direction_pct"), ])))
x$avg <- x$eop <- 100
s <- rw_score(align_rw(x))
stopifnot(is.na(s$mae_ratio), is.na(s$ratio))
for (args in list(list(1), list(2.1), list(21, 0), list(21, 1, -1))) {
  stopifnot(inherits(try(do.call(rw_calculator, args), silent = TRUE), "try-error"))
}
cat("R checks passed\n")
