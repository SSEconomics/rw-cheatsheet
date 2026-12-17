// ----------------------------------------------------------------------
// Random-walk benchmarks for period-average prices
// Stephen Snudden | https://github.com/SSEconomics/rw-cheatsheet
// Stata 16 or later. Run do examples/oil.do from the repository root.
// ----------------------------------------------------------------------
//
// avg is the period average. eop is the last price at the forecast origin.
// The forecast on row t is for the average in t+h. Use levels for trading.
//
// rwcalc, days(21) sigma(1) cost(.10)    Expected results under a daily RW
// rwtable price, date(date) freq(M)      Convert daily prices to monthly data
// rwtrade, cost(.10)                     Compare two entries for one position
// rwscore forecast, reference(eop)       Evaluate a model against the last close
// rwtest                                 Test the one-step restrictions

version 16

// **********************************************************************
// 1. Calculator. What should we expect if daily prices follow a random walk?
// **********************************************************************
capture program drop rwcalc
program define rwcalc, rclass
    version 16
    syntax [, Days(integer 21) Sigma(real 1) Cost(real 0.10)]
    if missing(`days', `sigma', `cost') | `days' < 2 | `sigma' <= 0 | `cost' < 0 {
        display as error "Use at least two days, positive volatility and nonnegative cost."
        exit 198
    }

    // Independent, zero-mean Gaussian daily changes. Sigma is in price units.
    // The gap is known at t. The change from the close to the next average is news.
    local n = `days'
    local var_gap  = `sigma'^2 * (`n' - 1) * (2*`n' - 1) / (6*`n')
    local var_news = `sigma'^2 * (`n' + 1) * (2*`n' + 1) / (6*`n')

    // Forecast error from the average = gap + news. From the close = news.
    local msfe_avg = `var_gap' + `var_news'
    local msfe_eop = `var_news'
    local mae_avg  = sqrt(2 * `msfe_avg' / _pi)
    local mae_eop  = sqrt(2 * `msfe_eop' / _pi)

    // Using the earlier average credits the trader with the absolute gap.
    local share = `var_gap' / `msfe_avg'
    local hit   = 0.5 + asin(sqrt(`share')) / _pi
    local gross = sqrt(2 * `var_gap' / _pi)

    tempname results
    matrix `results' = (`msfe_avg',        `msfe_eop'  \ ///
                        `mae_avg',         `mae_eop'   \ ///
                        100 * `hit',       50          \ ///
                        `gross',           0           \ ///
                        `gross' - `cost',  -`cost')
    matrix rownames `results' = MSFE MAE Direction_pct Gross Net
    matrix colnames `results' = avg eop
    _rwreport `results'
    return matrix results = `results'
end

// **********************************************************************
// 2. Data. One row per period. This command replaces the daily data.
// **********************************************************************
capture program drop rwtable
program define rwtable
    version 16
    syntax varname(numeric), Date(varname numeric) [Freq(string) LOG]
    if "`freq'" == "" local freq "M"
    if !inlist("`freq'", "M", "Q", "Y") error 198

    isid `date'
    assert `date' == floor(`date') & !missing(`varlist')

    // Take logs before averaging. Check n and last_date against the calendar.
    tempvar price period last_date
    quietly {
        gen double `price' = `varlist'
        gen long `last_date' = `date'
        if "`log'" != "" {
            assert `price' > 0
            replace `price' = ln(`price')
        }
        if "`freq'" == "M" gen long `period' = mofd(`date')
        if "`freq'" == "Q" gen long `period' = qofd(`date')
        if "`freq'" == "Y" gen long `period' = year(`date')

        sort `period' `last_date'
        assert `period' - `period'[_n-1] <= 1 if _n > 1
        keep `period' `price' `last_date'
        by `period': egen double avg = mean(`price')
        by `period': gen long n = _N
        by `period': keep if _n == _N

        rename (`period' `price' `last_date') (period eop last_date)
        order period avg eop n last_date
        format last_date %td
        if "`freq'" == "M" format period %tm
        if "`freq'" == "Q" format period %tq
    }
end

// Check the time index before constructing any leads or lags.
capture program drop _rwcheck
program define _rwcheck
    version 16
    confirm numeric variable period avg eop
    if _N < 2 error 2001
    isid period, sort
    assert period == floor(period) & !missing(avg, eop)
    assert period == period[_n-1] + 1 if _n > 1
end

// **********************************************************************
// 3. Trading. Keep one position and change only the assumed entry price.
// **********************************************************************
capture program drop rwtrade
program define rwtrade, rclass sortpreserve
    version 16
    syntax [, Cost(real 0.10) Forecast(varname numeric)]
    if `cost' < 0 | missing(`cost') error 198
    _rwcheck

    // Enter at t. Exit in equal daily amounts over period t+1.
    tempvar target position
    quietly {
        gen double `target' = avg[_n+1]
        if "`forecast'" == "" {
            gen byte `position' = sign(eop - avg)
        }
        else {
            replace `target' = . if missing(`forecast')
            gen byte `position' = sign(`forecast' - eop) if !missing(`forecast')
        }
        count if !missing(`target')
        if r(N) == 0 error 2000
    }

    tempname results
    matrix `results' = J(8, 2, .)
    local col = 0
    foreach entry in avg eop {
        local ++col
        tempvar error squared absolute profit
        quietly {
            // Score prices on all matched dates, including a zero position.
            gen double `error' = `target' - `entry'
            gen double `squared' = `error'^2
            gen double `absolute' = abs(`error')
            summarize `squared', meanonly
            matrix `results'[1, `col'] = r(mean)
            summarize `absolute', meanonly
            matrix `results'[2, `col'] = r(mean)

            // A flat outcome pays costs but gives no directional score.
            gen double `profit' = `position' * `error' if abs(`position') == 1
            count if `profit' > 0 & !missing(`profit')
            local hits = r(N)
            count if `profit' != 0 & !missing(`profit')
            local calls = r(N)
            summarize `profit', meanonly
            local trades = r(N)
            local gross = r(mean)
        }
        if `calls' > 0 matrix `results'[3, `col'] = 100 * `hits' / `calls'
        matrix `results'[4, `col'] = `gross'
        matrix `results'[5, `col'] = `gross' - `cost'
        matrix `results'[6, `col'] = `trades'
        matrix `results'[7, `col'] = `hits'
        matrix `results'[8, `col'] = `calls'
    }

    matrix rownames `results' = MSFE MAE Direction_pct Gross Net Trades Hits Calls
    matrix colnames `results' = avg eop
    _rwreport `results'
    return matrix results = `results'
end

// Display either comparison, keeping full precision until the last step.
capture program drop _rwreport
program define _rwreport
    version 16
    args table
    matlist `table', format(%12.4f) twidth(16)
    if `table'[1,1] > 0 & `table'[2,1] > 0 {
        local msfe_gain = 100 * (1 - `table'[1,2] / `table'[1,1])
        local mae_gain  = 100 * (1 - `table'[2,2] / `table'[2,1])
        display "Error reduction from the close   MSFE " %6.1f `msfe_gain' "%   MAE " %6.1f `mae_gain' "%"
    }
    display "Past average minus close   Direction " %6.1f (`table'[3,1] - `table'[3,2]) ///
        " pp   Gross profit " %7.2f (`table'[4,1] - `table'[4,2])
end

// **********************************************************************
// 4. Forecast evaluation. Hold the model forecast fixed across benchmarks.
// **********************************************************************
capture program drop rwscore
program define rwscore, rclass sortpreserve
    version 16
    syntax varname(numeric) [, H(integer 1) Reference(string)]
    if "`reference'" == "" local reference "eop"
    if !inlist("`reference'", "eop", "avg") | `h' < 1 | `h' >= _N error 198
    _rwcheck

    // Match t to t+h before filtering missing forecasts.
    tempvar target error change prediction squared absolute correct
    quietly {
        gen double `target' = avg[_n+`h'] if !missing(`varlist')
        gen double `error'  = `target' - `varlist'
        gen double `change' = `target' - `reference'

        // Use exactly the same dates for the model and benchmark.
        gen double `squared' = `error'^2
        gen double `absolute' = abs(`error')
        summarize `squared', meanonly
        local n = r(N)
        if `n' == 0 error 2000
        local msfe = r(mean)
        summarize `absolute', meanonly
        local mae = r(mean)

        replace `squared' = `change'^2
        replace `absolute' = abs(`change')
        summarize `squared', meanonly
        local base_msfe = r(mean)
        summarize `absolute', meanonly
        local base_mae = r(mean)

        // Measure both directions from the same price. Omit ties.
        gen double `prediction' = `varlist' - `reference'
        gen byte `correct' = sign(`prediction') == sign(`change') ///
            if !missing(`prediction', `change') & `prediction' != 0 & `change' != 0
        count if `correct' == 1
        local hits = r(N)
        count if !missing(`correct')
        local calls = r(N)
    }

    local ratio = `msfe' / `base_msfe'
    local mae_ratio = `mae' / `base_mae'
    local mda = `hits' / `calls'
    display as text "`reference'   N = `n'   Relative MSFE = " as result %6.4f `ratio' ///
        as text "   Relative MAE = " as result %6.4f `mae_ratio' ///
        as text "   MDA = " as result %5.2f (100 * `mda') "% (`hits'/`calls')"

    return scalar n = `n'
    return scalar msfe = `msfe'
    return scalar reference_msfe = `base_msfe'
    return scalar ratio = `ratio'
    return scalar mae = `mae'
    return scalar reference_mae = `base_mae'
    return scalar mae_ratio = `mae_ratio'
    return scalar hits = `hits'
    return scalar calls = `calls'
    return scalar mda = `mda'
end

// **********************************************************************
// 5. One-step diagnostics. Test the restrictions in Section 7.
// **********************************************************************
capture program drop rwtest
program define rwtest, rclass sortpreserve
    version 16
    syntax [, LOG]
    _rwcheck
    tempvar growth gap relative lag_g lag_z

    quietly {
        // With log, supply averages of log prices and log closing prices.
        if "`log'" != "" {
            gen double `growth'   = avg[_n+1] - avg
            gen double `gap'      = eop - avg
            gen double `relative' = avg[_n+1] - eop
        }
        else {
            assert avg != 0 & eop != 0 if _n < _N
            gen double `growth'   = avg[_n+1] / avg - 1
            gen double `gap'      = eop / avg - 1
            gen double `relative' = avg[_n+1] / eop - 1
        }
        gen double `lag_g' = `growth'[_n-1]
        gen double `lag_z' = `relative'[_n-1]

        // Lagged growth alone. This slope is descriptive.
        regress `growth' `lag_g', vce(robust)
        local naive = _b[`lag_g']

        // Include the closing-price gap. Test all three restrictions jointly.
        regress `growth' `gap' `lag_g', vce(robust)
        if e(rank) != 3 error 498
        local b1 = _b[`gap']
        local b2 = _b[`lag_g']
        test (_cons = 0) (`gap' = 1) (`lag_g' = 0)
        if r(df) != 3 error 498
        local p1 = chi2tail(3, 3*r(F))

        // Growth relative to the last close. Use the same HC1 Wald convention.
        regress `relative' `lag_z', vce(robust)
        if e(rank) != 2 error 498
        local bz = _b[`lag_z']
        test (_cons = 0) (`lag_z' = 0)
        if r(df) != 2 error 498
        local p2 = chi2tail(2, 2*r(F))
    }

    display "Lagged growth alone (descriptive) " %7.4f `naive'
    display "Gap " %7.4f `b1' "   Lagged growth " %7.4f `b2' "   Joint Wald p " %7.4f `p1'
    display "Lagged relative growth " %7.4f `bz' "   Joint Wald p " %7.4f `p2'
    return scalar gap_p = `p1'
    return scalar relative_p = `p2'
end
