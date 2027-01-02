// The map of 10 km squares and the chart of years. Data: results/grid/*.csv, made by ukrain.grid_scores.
(async () => {
  const root = document.getElementById("grid-explorer");
  if (!root) return;
  const [squares, years, summary] = await Promise.all(["squares", "years", "summary"].map((f) =>
    d3.csv(`${root.dataset.base}results/grid/haduk_grid-ceh_gear-${f}.csv`, d3.autoType)));
  const MEASURES = {
    total_diff_pct: "Difference in total rain",
    wettest_day_diff_pct: "Difference on the wettest day of the year",
    wettest_five_diff_pct: "Difference in the wettest five days in a row",
    mismatch_pct: "Rain that does not match",
    correlation: "Correlation",
  };
  const REGIONS = ["Northern Ireland", "West Scotland", "East Scotland", "North-west England", "North-east England",
    "Wales", "Midlands and Severn", "East England", "South-west England", "South-east England"];
  const PERIODS = {"All years": "1961 to 2016", "1960s": "1961 to 1971", "1970s": "1971 to 1981", "1980s": "1981 to 1991",
    "1990s": "1991 to 2001", "2000s": "2001 to 2011", "2010s": "2011 to 2016"};

  const controls = d3.select(root).append("div").attr("class", "ex-controls");
  const pick = (label, options) => {
    const s = controls.append("label").text(label).append("select").on("change", draw);
    s.selectAll("option").data(Object.entries(options)).join("option").attr("value", (d) => d[0]).text((d) => d[1]);
    return {get value() { return s.property("value"); }};
  };
  const measure = pick("Measure", MEASURES), period = pick("Years, for the map", PERIODS);
  const note = d3.select(root).append("p").attr("class", "ex-note").attr("aria-live", "polite");
  const grid = d3.select(root).append("div").attr("class", "ex-grid");
  const map = grid.append("figure").attr("class", "ex-map"), side = grid.append("div");
  const table = d3.select(root).append("details");
  const dark = () => document.body.classList.contains("quarto-dark");
  const heading = (text) => d3.create("p").attr("class", "ex-heading").text(text).node();

  function draw() {
    const m = measure.value, p = period.value, signed = m.endsWith("diff_pct"), corr = m === "correlation";
    const fmt = (v) => v == null || isNaN(v) ? "" : signed ? `${d3.format("+.1f")(v)}%` : corr ? d3.format(".3f")(v) : `${d3.format(".1f")(v)}%`;
    const ink = dark() ? "#9c9c9c" : "#666666", mid = dark() ? "#383838" : "#efefef";
    const label = `${MEASURES[m]}${corr ? "" : ", %"}`;
    const scale = (values) => { // one scale for every choice of years, so that maps can be compared
      if (signed) {
        const top = d3.quantile(values.map(Math.abs), 0.97) || 1;
        return {type: "diverging", domain: [-top, top], range: [dark() ? "#eb6263" : "#dc3c3d", mid, dark() ? "#338ced" : "#1b64be"],
          interpolate: "rgb", clamp: true, legend: true, label};
      }
      return {type: "linear", domain: [d3.quantile(values, 0.03), d3.quantile(values, 0.97)],
        range: dark() ? ["#0e3d7e", "#cce3fd"] : ["#cce3fd", "#0e3d7e"], clamp: true, legend: true, label};
    };
    const all = summary.find((d) => d.size_km === 10 && d.period === p && d.season === "All year" && d.region === "Everywhere" && d.measure === m);
    note.text(`October ${PERIODS[p].replace("to ", "to September ")}. Median of ${d3.format(",")(all.squares)} squares: ${fmt(all.median)}. `
      + `Eight in ten lie between ${fmt(all.tenth)} and ${fmt(all.ninetieth)}.${signed ? " Above zero means HadUK-Grid has more." : ""}`);
    const rows = squares.filter((d) => d.period === p && d[m] != null);
    map.node().replaceChildren(Plot.plot({
      width: 430, height: 720, margin: 4, style: {fontSize: "13px", background: "none"},
      projection: {type: "reflect-y", domain: {type: "MultiPoint", coordinates: [[-20000, 0], [660000, 1220000]]}},
      color: scale(squares.map((d) => d[m]).filter((v) => v != null)), ariaLabel: `Map of ${label}, in squares of 10 km`,
      marks: [
        Plot.rect(rows, {x1: (d) => d.x - 5000, x2: (d) => d.x + 5000, y1: (d) => d.y - 5000, y2: (d) => d.y + 5000, fill: m, inset: 0.15}),
        Plot.tip(rows, Plot.pointer({x: "x", y: "y", title: (d) => `${d.region}\n${MEASURES[m]}: ${fmt(d[m])}`})),
      ],
    }));
    const mine = years.filter((d) => d.measure === m && d.region !== "Everywhere");
    side.node().replaceChildren(heading(`${MEASURES[m]}, by region and year`), Plot.plot({
      width: 520, height: 330, marginLeft: 140, marginRight: 18, marginBottom: 40, style: {fontSize: "13px", background: "none"},
      color: scale(mine.map((d) => d.median)), ariaLabel: `${label} by region and year`,
      x: {type: "band", domain: d3.range(1961, 2016), ticks: d3.range(1965, 2016, 10), tickFormat: "d", tickSize: 3, label: "Year starting in October", labelArrow: "none"},
      y: {domain: REGIONS, label: null, tickSize: 0},
      marks: [
        Plot.cell(mine, {x: "water_year", y: "region", fill: "median", inset: 0.4}),
        Plot.tip(mine, Plot.pointer({x: "water_year", y: "region", title: (d) =>
          `${d.region}, October ${d.water_year} to September ${d.water_year + 1}\nMedian ${fmt(d.median)}\nMiddle 80%: ${fmt(d.tenth)} to ${fmt(d.ninetieth)}`})),
        Plot.axisY({tickSize: 0, label: null, fill: ink}),
      ],
    }));
    table.html("<summary>Regions by decade, as a table</summary>");
    const cols = Object.keys(PERIODS), t = table.append("table").attr("class", "table table-sm");
    t.append("thead").append("tr").selectAll("th").data(["Region", ...cols]).join("th").text((d) => d);
    const cell = d3.index(summary.filter((d) => d.size_km === 10 && d.season === "All year" && d.measure === m), (d) => d.region, (d) => d.period);
    t.append("tbody").selectAll("tr").data(["Everywhere", ...REGIONS]).join("tr").selectAll("td")
      .data((r) => [r, ...cols.map((c) => fmt(cell.get(r)?.get(c)?.median))]).join("td").text((d) => d);
  }
  draw();
  new MutationObserver(draw).observe(document.body, {attributes: true, attributeFilter: ["class"]});
})();
