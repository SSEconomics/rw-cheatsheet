* From the repository root: do tests/check.do
version 16
do code/rw_benchmarks.do
preserve
tempname tab
foreach market in wti brent {
    import delimited using "examples/`market'.csv", clear varnames(1) stringcols(1) asdouble
    gen int t = monthly(period,"YM")
    drop period
    rename t period
    gen double forecast = (avg+eop)/2
    rwscore forecast
    if "`market'"=="wti" {
        assert r(n)==490 & r(hits)==229 & r(calls)==490 & abs(r(ratio)-1.19759458604)<1e-8
        rwscore forecast, reference(avg)
        assert r(hits)==353 & r(calls)==490 & abs(r(ratio)-.72190127096)<1e-8
        rwtest
        assert abs(r(gap_p)-.06484129371)<1e-6 & abs(r(relative_p)-.01438772134)<1e-6
    }
    else {
        assert r(n)==473 & r(hits)==200 & r(calls)==469 & abs(r(ratio)-1.16268902650)<1e-8
        rwscore forecast, reference(avg)
        assert r(hits)==348 & r(calls)==471 & abs(r(ratio)-.74142356245)<1e-8
    }
    rwscore forecast
    assert abs(r(mae_ratio) - r(mae) / r(reference_mae)) < 1e-9
    rwtrade
    matrix `tab' = r(results)
    if "`market'" == "wti" {
        assert `tab'[7,1] == 353 & `tab'[7,2] == 261
        assert `tab'[8,1] == 490 & `tab'[8,2] == 490
        assert abs(`tab'[4,1] - 2.227774489796) < 1e-8
        assert abs(`tab'[4,2] - .368815306122) < 1e-8
    }
    else {
        assert `tab'[7,1] == 348 & `tab'[7,2] == 269
        assert `tab'[8,1] == 471 & `tab'[8,2] == 469
        assert abs(`tab'[4,1] - 2.384156303715) < 1e-8
        assert abs(`tab'[4,2] - .447850571231) < 1e-8
    }
    rwscore eop
    assert r(ratio)==1 & missing(r(mda))
    rwscore forecast, h(3)
    assert r(n)==_N-3
    drop in 3
    capture rwscore forecast
    assert _rc!=0
}
clear
input str10 day double price
"2020-01-02" 90
"2020-01-31" 100
"2020-02-03" 99
"2020-02-28" 103
end
gen long date = daily(day,"YMD")
rwtable price, date(date)
assert _N==2 & avg[1]==95 & eop[1]==100 & avg[2]==101 & eop[2]==103

// Expected results for the calculator's default settings
rwcalc, days(21) sigma(1) cost(.10)
tempname t
matrix `t' = r(results)
assert abs(`t'[1,1] - 14.01587301587) < 1e-8
assert abs(`t'[1,2] - 7.507936507937) < 1e-8
assert abs(`t'[2,1] - 2.987102590956) < 1e-8
assert abs(`t'[2,2] - 2.186252691395) < 1e-8
assert abs(`t'[3,1] - 73.8635008134) < 1e-8 & `t'[3,2] == 50
assert abs(`t'[4,1] - 2.03545598289) < 1e-8 & `t'[4,2] == 0
assert abs(`t'[5,1] - 1.93545598289) < 1e-8 & abs(`t'[5,2] + .10) < 1e-8

// A flat outcome pays costs. A zero position earns no profit and pays no cost.
clear
input int period double avg double eop double forecast
1  95 100 102
2  99 101   .
3 101 101 101
4 100 100 100
end
rwtrade
matrix `t' = r(results)
assert `t'[6,1] == 2 & `t'[6,2] == 2
assert `t'[8,1] == 2 & `t'[8,2] == 1
assert `t'[4,1] == 3 & `t'[4,2] == -.5
assert abs(`t'[5,1] - 2.9) < 1e-8 & abs(`t'[5,2] + .6) < 1e-8
rwtrade, forecast(forecast)
matrix `t' = r(results)
assert `t'[4,1] == 4 & `t'[4,2] == -1
rwscore forecast
assert r(n) == 2
replace eop = avg
rwtrade
matrix `t' = r(results)
assert missing(`t'[3,1]) & missing(`t'[4,1])
replace avg = 100
replace eop = 100
rwscore forecast
assert missing(r(mae_ratio)) & missing(r(ratio))
capture rwcalc, days(1)
assert _rc != 0
restore
display "Stata checks passed"
