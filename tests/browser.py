"""Run with Playwright and Chromium from the repository root."""

import csv
import math
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

with sync_playwright() as driver:
    browser = driver.chromium.launch(
        executable_path=os.environ.get("CHROME"), args=["--disable-gpu"]
    )
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(Path("docs/index.html").resolve().as_uri())
    page.set_default_timeout(3000)
    assert not page.locator('input[type="file"], select, details').count()
    assert page.locator("input").count() == 3
    assert page.locator("#outcomes tbody th").evaluate_all(
        "cells => cells.slice(0,3).map(c=>c.firstChild.textContent)"
    ) == ["MSFE ($²)", "MAE", "Direction correct"]

    def errors_shown():
        return [
            page.inner_text("#" + k) for k in ("avgMSFE", "closeMSFE", "avgMAE", "closeMAE")
        ]

    defaults = ["14.02", "7.51", "$2.99", "$2.19"]
    assert errors_shown() == defaults
    assert "26.8%" in page.inner_text("#msfe")
    assert page.inner_text("#hit") == "73.9%"
    assert page.inner_text("#gross") == "+$2.04"
    assert page.inner_text("#net") == "+$1.94"
    assert page.inner_text("#fairNet") == "−$0.10"
    for width in [320, 390, 768, 1050]:
        page.set_viewport_size({"width": width, "height": 860})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for n in [5, 21, 63, 252]:
        page.click(f'[data-days="{n}"]')
        assert page.inner_text("#n") == str(n)

    series = page.evaluate("""() => Array.from({length: 251}, (_, i) => {
      const slider = document.getElementById('days');
      slider.value = i + 2;
      slider.dispatchEvent(new Event('input'));
      return ['hit','gross','net','msfe','fairHit','fairGross','fairNet','avgMSFE','closeMSFE','avgMAE','closeMAE'].map(
          id => document.getElementById(id).textContent);
    })""")
    for n, (hit, gross, net, msfe, fair_hit, fair_gross, fair_net, *losses) in enumerate(
        series, 2
    ):
        # Independently sum the squared daily innovation weights.
        past = sum((k / n) ** 2 for k in range(1, n))
        future = past + 1
        accuracy = 0.5 + math.atan(math.sqrt(past / future)) / math.pi
        assert f"{1-math.sqrt(future/(past+future)):.1%}" in msfe, n
        variances = (past + future, future)
        # Browser formatting rounds half cents away from zero.
        expected = (*variances, *(math.sqrt(2 * v / math.pi) for v in variances))
        for shown, value in zip(losses, expected, strict=True):
            assert abs(float(shown.lstrip("$")) - value) <= 0.0050000001, (n, shown, value)
        profit = math.sqrt(2 / math.pi) * math.sqrt(past)
        assert hit == f"{accuracy:.1%}" and f"{past/(past+future):.1%}" in msfe, n
        assert (gross, net) == (f"+${profit:.2f}", f"+${profit-.1:.2f}"), n
        assert (fair_hit, fair_gross, fair_net) == ("50.0%", "$0.00", "−$0.10")

    def set_slider(name, value):
        page.locator("#" + name).evaluate(
            """(input, v) => {
            input.value=v; input.dispatchEvent(new Event('input'));
        }""",
            value,
        )

    set_slider("days", 21)
    set_slider("sigma", 2)
    doubled = ["56.06", "30.03", "$5.97", "$4.37"]
    assert errors_shown() == doubled
    set_slider("cost", 0)
    assert errors_shown() == doubled
    assert page.inner_text("#net") == page.inner_text("#gross")
    assert page.inner_text("#fairNet") == "$0.00"
    set_slider("days", 2)
    set_slider("sigma", 0.10)
    set_slider("cost", 1)
    assert errors_shown() == ["0.015", "0.0125", "$0.10", "$0.09"]
    assert page.inner_text("#net") == "−$0.96"
    assert page.inner_text("#fairNet") == "−$1.00"
    set_slider("days", 252)
    set_slider("sigma", 5)
    assert page.inner_text("#stataCommand") == "rwcalc, days(252) sigma(5.00) cost(1.00)"
    assert page.inner_text("#rpCommand") == "rw_calculator(days=252, sigma=5.00, cost=1.00)"
    assert page.inner_text("#gross") == "+$36.45"
    assert page.inner_text("#hit") == "74.9%"

    # The historical signal is identical for both entries, irrespective of slider values.
    with open("examples/wti.csv") as f:
        rows = list(csv.DictReader(f))
    grid = page.locator("#history tbody tr").evaluate_all(
        "rows => rows.map(r => [...r.cells].slice(1).map(c => c.textContent))"
    )
    for col, field in enumerate(["avg", "eop"]):
        profits = []
        for x, y in zip(rows, rows[1:]):
            gap = float(x["eop"]) - float(x["avg"])
            if gap:
                profits.append(math.copysign(1, gap) * (float(y["avg"]) - float(x[field])))
        wins = sum(v > 0 for v in profits)
        calls = sum(v != 0 for v in profits)
        assert grid[0][col] == f"{wins/calls:.1%} ({wins}/{calls})"
        assert grid[1][col] == f"+${sum(profits)/len(profits):.2f}"
    page.click("#reset")
    assert errors_shown() == defaults
    assert [page.inner_text("#" + k) for k in ("n", "gross", "net")] == [
        "21",
        "+$2.04",
        "+$1.94",
    ]
    assert not errors, errors
    browser.close()
    print(
        "Calculator passed. Checked 251 period lengths, four widths, costs, volatility and WTI."
    )
