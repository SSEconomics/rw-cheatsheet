// ----------------------------------------------------------------------
// Random-Walk Forecasting
// Topic: Spurious Forecast Gains and Profits
// Stephen Snudden | https://github.com/SSEconomics/rw-cheatsheet
// ----------------------------------------------------------------------
// Run do examples/oil.do from the repository root.
//
// Questions
// 1. How often does the rule get the direction right under a daily random walk?
// 2. How much does the assumed entry price change measured profits?
// 3. Does a midpoint forecast beat the last close?

version 16
do code/rw_benchmarks.do

// Input settings (change here)
local days  = 21       // Trading days per period
local sigma = 1.00     // Standard deviation of daily price changes
local cost  = 0.10     // Cost to open and close one unit

// **********************************************************************
// 1. Expected results under a daily random walk
// **********************************************************************
display _n "1. Daily random walk, `days' trading days"
rwcalc, days(`days') sigma(`sigma') cost(`cost')

// Monthly prices. avg = monthly average, eop = last daily price.
preserve
foreach market in wti brent {
    import delimited using "examples/`market'.csv", clear varnames(1) stringcols(1) asdouble
    gen int time = monthly(period, "YM")
    drop period
    rename time period
    format period %tm
    tsset period

    // ******************************************************************
    // 2. Calculator. Keep the position fixed and change the entry price.
    // ******************************************************************
    // Buy when eop > avg. Sell short when eop < avg. Exit at next month's average.
    display _n "2. " upper("`market'") " - Same trade, two entry prices"
    rwtrade, cost(`cost')

    // ******************************************************************
    // 3. README. Keep the price forecast fixed and change the benchmark.
    // ******************************************************************
    // Replace the midpoint with your forecast made at t for t+1.
    gen double forecast = (avg + eop) / 2
    display _n "3. " upper("`market'") " - Midpoint forecast"
    rwscore forecast, h(1) reference(avg)
    rwscore forecast, h(1) reference(eop)

    // Optional. Trade on the model forecast, or run the one-step regressions.
    // rwtrade, forecast(forecast) cost(`cost')
    // rwtest
}
restore
