// The interactive map and charts on the results page. Data: results/*.csv, made by ukrain.agreement.
(async () => {
  const root = document.getElementById("explorer");
  if (!root) return;
  const base = root.dataset.base;
  const [summary, places, land] = await Promise.all([
    d3.csv(`${base}results/agreement-summary.csv`, d3.autoType),
    d3.csv(`${base}results/catchments.csv`, d3.autoType),
    d3.json(`${base}assets/great-britain.json`),
  ]);
  const place = new Map(places.map((d) => [d.gauge, d]));
  const NAMES = {ceh_gear: "CEH-GEAR", haduk_grid: "HadUK-Grid", era5: "ERA5", era5_land: "ERA5-Land", grad_gb: "GRaD-GB", ceh_gear1hr: "CEH-GEAR1hr"};
  const MEASURES = {
    total_diff_pct: ["Difference in total rain", "%", "day hour"],
    mismatch_pct: ["Rain that does not match", "%", "day hour"],
    correlation: ["Correlation", "", "day hour"],
    wet_hours_pct_diff_pct: ["Difference in number of wet hours", "%", "hour"],
    wet_intensity_diff_pct: ["Difference in rain per wet hour", "%", "hour"],
    heaviest_diff_pct: ["Difference in the heaviest hours", "%", "hour"],
  };
  const PAIRS = [...d3.group(summary, (d) => `${d.step}|${d.a}|${d.b}`).keys()];
  const WHEN = ["All year|All days", "Winter|All days", "Spring|All days", "Summer|All days", "Autumn|All days",
    "All year|Mostly frontal", "All year|Mixed origin", "All year|Mostly convective", "All year|Widespread", "All year|Mixed", "All year|Patchy"];
  const pairName = (k) => { const [s, a, b] = k.split("|"); return `${NAMES[a]} against ${NAMES[b]}, ${s === "day" ? "daily" : "hourly"}`; };
  const whenName = (k) => { const [s, d] = k.split("|"); return d === "All days" ? s : d === "Mixed origin" ? "Frontal and convective rain" : `${d} rain`; };
  const ORDER = {
    region: ["East Scotland", "West Scotland", "North-east England", "North-west England", "Midlands and Severn",
      "Wales", "East England", "South-east England", "South-west England"],
    area: ["Under 50", "50 to 200", "200 to 1,000", "Over 1,000"],
    height: ["Under 100", "100 to 200", "200 to 300", "Over 300"],
  };
  const GROUPS = {region: "Region", area: "Catchment area, km²", height: "Average height, m"};

  const controls = d3.select(root).append("div").attr("class", "ex-controls");
  const pick = (label, options, name) => {
    const l = controls.append("label").text(label);
    const s = l.append("select").on("change", draw);
    const fill = (o, keep) => { s.selectAll("option").data(o).join("option").attr("value", (d) => d).text(name);
      if (o.includes(keep)) s.property("value", keep); };
    fill(options);
    return {get value() { return s.property("value"); }, fill};
  };
  const pair = pick("Products", PAIRS, pairName);
  const measure = pick("Measure", Object.keys(MEASURES), (k) => MEASURES[k][0]);
  const when = pick("When", WHEN, whenName);
  pair.fill(PAIRS, "day|grad_gb|ceh_gear");
  const note = d3.select(root).append("p").attr("class", "ex-note").attr("aria-live", "polite");
  const grid = d3.select(root).append("div").attr("class", "ex-grid");
  const map = grid.append("figure").attr("class", "ex-map"), side = grid.append("div");
  const table = d3.select(root).append("details");
  const files = new Map();
  const load = (key) => {  // scores for one pair of products, fetched once
    if (!files.has(key)) files.set(key, d3.csv(`${base}results/by-catchment/${key.replaceAll("|", "-")}.csv`, d3.autoType));
    return files.get(key);
  };
  const dark = () => document.body.classList.contains("quarto-dark");

  const heading = (text) => d3.create("p").attr("class", "ex-heading").text(text).node();

  async function draw() {
    const key = pair.value, step = key.split("|")[0];
    const scores = await load(key);
    if (key !== pair.value) return;  // the choice changed while this was loading
    measure.fill(Object.keys(MEASURES).filter((m) => MEASURES[m][2].includes(step)), measure.value);
    const [, a, b] = pair.value.split("|"), m = measure.value, [season, days] = when.value.split("|");
    const mine = (d) => d.step === step && d.a === a && d.b === b && d.season === season && d.days === days;
    const unit = MEASURES[m][1], signed = m.endsWith("diff_pct");
    const fmt = (v) => v == null || isNaN(v) ? "" : signed ? `${d3.format("+.1f")(v)}%` : unit ? `${d3.format(".1f")(v)}%` : d3.format(".2f")(v);
    const rows = scores.filter((d) => mine(d) && d[m] != null).map((d) => ({...place.get(d.gauge), v: d[m]}));
    const ink = dark() ? "#9c9c9c" : "#666666", mid = dark() ? "#383838" : "#efefef";
    const all = summary.find((d) => mine(d) && d.measure === m && d.group === "Everywhere");
    note.text(all ? `Median of ${all.catchments} catchments: ${fmt(all.median)}. Eight in ten lie between ${fmt(all.tenth)} and ${fmt(all.ninetieth)}.`
      + (signed ? ` Above zero means ${NAMES[a]} has more.` : "") : "Too few catchments.");
    const top = d3.quantile(rows.map((d) => Math.abs(d.v)), 0.95) || 1;
    const color = signed
      ? {type: "diverging", domain: [-top, top], range: [dark() ? "#eb6263" : "#dc3c3d", mid, dark() ? "#338ced" : "#1b64be"], interpolate: "rgb", clamp: true}
      : {type: "linear", domain: d3.extent(rows, (d) => d.v), range: dark() ? ["#0e3d7e", "#cce3fd"] : ["#cce3fd", "#0e3d7e"], clamp: true};
    const label = `${MEASURES[m][0]}${unit ? `, ${unit}` : ""}`;
    map.node().replaceChildren(Plot.plot({
      width: 430, height: 640, margin: 4, style: {fontSize: "13px", background: "none"},
      projection: {type: "transverse-mercator", rotate: [2, 0], domain: {type: "MultiPoint", coordinates: [[-7.6, 57.7], [1.9, 52.5], [-5, 49.8], [-3, 58.8]]}},
      color: {...color, legend: true, label}, ariaLabel: `Map of ${label}, one dot for each catchment`,
      marks: [
        Plot.geo(land, {fill: dark() ? "#242424" : "#f9f9f9", stroke: dark() ? "#474747" : "#c2c2c2"}),
        Plot.dot(rows, {x: "lon", y: "lat", r: 4.2, fill: "v", stroke: ink, strokeWidth: 0.5, sort: {channel: "-r"},
          channels: {Catchment: "name", Region: "region", [MEASURES[m][0]]: (d) => fmt(d.v)},
          tip: {format: {x: false, y: false, fill: false, r: false}}}),
      ],
    }));
    const sets = Object.keys(GROUPS).map((g) => [g, summary.filter((d) => mine(d) && d.measure === m && d.group === g)
      .sort((p, q) => ORDER[g].indexOf(p.value) - ORDER[g].indexOf(q.value))]);
    const every = sets.flatMap(([, s]) => s), ext = [d3.min(every, (d) => d.tenth), d3.max(every, (d) => d.ninetieth)];
    const dom = signed ? [Math.min(0, ext[0]), Math.max(0, ext[1])] : ext;
    side.node().replaceChildren(...sets.flatMap(([g, s]) => [heading(GROUPS[g]), Plot.plot({
      width: 430, height: 28 + 24 * s.length + (g === "height" ? 18 : 0), marginLeft: 140, marginTop: 6, marginRight: 16,
      marginBottom: g === "height" ? 40 : 22, style: {fontSize: "13px", background: "none"},
      ariaLabel: `${label} by ${GROUPS[g]}`,
      x: {domain: dom, nice: true, grid: true, label: g === "height" ? label : null, labelArrow: "none"},
      y: {domain: s.map((d) => d.value), label: null, tickSize: 0},
      marks: [
        signed ? Plot.ruleX([0], {stroke: ink}) : null,
        Plot.ruleY(s, {y: "value", x1: "tenth", x2: "ninetieth", stroke: dark() ? "#1b64be" : "#84b9f3", strokeWidth: 4, strokeLinecap: "round"}),
        Plot.dot(s, {y: "value", x: "median", r: 5, fill: dark() ? "#9dc8f7" : "#0f4a96"}),
        Plot.tip(s, Plot.pointerY({y: "value", x: "median", title: (d) =>
          `${d.value}\nMedian ${fmt(d.median)}\nMiddle 80%: ${fmt(d.tenth)} to ${fmt(d.ninetieth)}\n${d.catchments} catchments`})),
      ],
    })]));
    table.html("<summary>The same numbers as a table</summary>");
    const t = table.append("table").attr("class", "table table-sm");
    t.append("thead").append("tr").selectAll("th").data(["Group", "Catchments", "Median", "Lowest tenth below", "Highest tenth above"]).join("th").text((d) => d);
    t.append("tbody").selectAll("tr").data(every).join("tr").selectAll("td")
      .data((d) => [`${GROUPS[d.group]}: ${d.value}`, d.catchments, fmt(d.median), fmt(d.tenth), fmt(d.ninetieth)]).join("td").text((d) => d);
  }
  draw();
  new MutationObserver(draw).observe(document.body, {attributes: true, attributeFilter: ["class"]});
})();
