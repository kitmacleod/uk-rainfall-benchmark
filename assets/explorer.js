// The front page: a map and charts for each question. Data: results/, made by ukrain.agreement and ukrain.grid_scores.
(async () => {
  const root = document.getElementById("explorer");
  root.classList.add("js");

  const NAMES = {ceh_gear: "CEH-GEAR", haduk_grid: "HadUK-Grid", grad_gb: "GRaD-GB", ceh_gear1hr: "CEH-GEAR1hr", era5: "ERA5", era5_land: "ERA5-Land", radar: "radar"};
  const MEASURES = {
    total_diff_pct: "Difference in total rain",
    mismatch_pct: "Rain that does not match",
    correlation: "Correlation",
    wet_hours_pct_diff_pct: "Difference in the number of wet hours",
    wet_intensity_diff_pct: "Difference in rain per wet hour",
    heaviest_diff_pct: "Difference in the heaviest hours",
    wettest_day_diff_pct: "Difference on the wettest day of the year",
    wettest_five_diff_pct: "Difference in the wettest five days",
  };
  // Each choice: its name, the products, the measure and the charts. "decades" and "squares" are both maps of
  // 10 km squares. The first covers 1961 to 2016 by decade, and the second October 2006 to September 2016 by season.
  const catchments = (name, step, a, b, measure, charts) => ({name, kind: "catchments", step, a, b, measure, charts});
  const decades = (name, measure, charts) => ({name, kind: "decades", a: "haduk_grid", b: "ceh_gear", measure, charts});
  const squares = (name, a, b, measure, charts) => ({name, kind: "squares", a, b, measure, charts});
  const QUESTIONS = {
    rain: [
      catchments("Radar and gauges: GRaD-GB against CEH-GEAR", "day", "grad_gb", "ceh_gear", "total_diff_pct", ["when", "region"]),
      catchments("Radar and gauges: GRaD-GB against HadUK-Grid", "day", "grad_gb", "haduk_grid", "total_diff_pct", ["when", "region"]),
      catchments("Gauges only: HadUK-Grid against CEH-GEAR", "day", "haduk_grid", "ceh_gear", "total_diff_pct", ["when", "region"]),
      squares("Both islands: radar against ERA5", "radar", "era5", "total_diff_pct", ["when", "place"]),
      squares("UK: radar against HadUK-Grid", "radar", "haduk_grid", "total_diff_pct", ["when", "place"]),
      squares("UK: ERA5 against HadUK-Grid", "era5", "haduk_grid", "total_diff_pct", ["when", "place"]),
      catchments("Weather model: ERA5 against CEH-GEAR", "day", "era5", "ceh_gear", "total_diff_pct", ["when", "region"]),
    ],
    intense: [
      catchments("Heaviest hours: GRaD-GB against CEH-GEAR1hr", "hour", "grad_gb", "ceh_gear1hr", "heaviest_diff_pct", ["when", "region"]),
      catchments("Heaviest hours: ERA5 against CEH-GEAR1hr", "hour", "era5", "ceh_gear1hr", "heaviest_diff_pct", ["when", "region"]),
      catchments("Rain per wet hour: GRaD-GB against CEH-GEAR1hr", "hour", "grad_gb", "ceh_gear1hr", "wet_intensity_diff_pct", ["when", "region"]),
      catchments("Number of wet hours: GRaD-GB against CEH-GEAR1hr", "hour", "grad_gb", "ceh_gear1hr", "wet_hours_pct_diff_pct", ["when", "region"]),
      decades("Wettest day of the year: HadUK-Grid against CEH-GEAR", "wettest_day_diff_pct", ["decade", "place"]),
      decades("Wettest five days in a row: HadUK-Grid against CEH-GEAR", "wettest_five_diff_pct", ["decade", "place"]),
      squares("Wettest day of the year, UK: ERA5 against HadUK-Grid", "era5", "haduk_grid", "wettest_day_diff_pct", ["place"]),
    ],
    area: [
      catchments("Every hour: GRaD-GB against CEH-GEAR1hr", "hour", "grad_gb", "ceh_gear1hr", "correlation", ["area", "height"]),
      catchments("Every hour: ERA5 against CEH-GEAR1hr", "hour", "era5", "ceh_gear1hr", "correlation", ["area", "height"]),
      catchments("Every day: GRaD-GB against CEH-GEAR", "day", "grad_gb", "ceh_gear", "mismatch_pct", ["area", "height"]),
      decades("Every day: HadUK-Grid against CEH-GEAR, in squares", "mismatch_pct", ["size", "place"]),
      squares("Every day, UK: radar against HadUK-Grid, in squares", "radar", "haduk_grid", "mismatch_pct", ["size", "place"]),
      squares("Every day, both islands: radar against ERA5, in squares", "radar", "era5", "mismatch_pct", ["size", "place"]),
    ],
    years: [
      decades("Total rain: HadUK-Grid against CEH-GEAR", "total_diff_pct", ["years", "decade"]),
      squares("Both islands: radar against ERA5, 2006 to 2016", "radar", "era5", "total_diff_pct", ["years", "place"]),
      squares("UK: radar against HadUK-Grid, 2006 to 2016", "radar", "haduk_grid", "total_diff_pct", ["years", "place"]),
      squares("UK: ERA5 against HadUK-Grid, 2006 to 2016", "era5", "haduk_grid", "total_diff_pct", ["years", "place"]),
      decades("Wettest day of the year: HadUK-Grid against CEH-GEAR", "wettest_day_diff_pct", ["years", "decade"]),
      decades("Rain that does not match: HadUK-Grid against CEH-GEAR", "mismatch_pct", ["years", "decade"]),
    ],
  };
  const WHEN = {
    "All year|All days": "All year", "Winter|All days": "Winter", "Spring|All days": "Spring", "Summer|All days": "Summer",
    "Autumn|All days": "Autumn", "All year|Mostly frontal": "Mostly frontal rain",
    "All year|Mixed origin": "Frontal and convective rain", "All year|Mostly convective": "Mostly convective rain", "All year|Widespread": "Widespread rain", "All year|Mixed": "Mixed rain", "All year|Patchy": "Patchy rain",
  };
  const SEASONS = {"All year": "All year", Winter: "Winter", Spring: "Spring", Summer: "Summer", Autumn: "Autumn"};
  const PERIODS = {
    "All years": "1961 to 2016", "1960s": "1961 to 1971", "1970s": "1971 to 1981", "1980s": "1981 to 1991",
    "1990s": "1991 to 2001", "2000s": "2001 to 2011", "2010s": "2011 to 2016",
  };
  const REGIONS = ["Ireland", "Northern Ireland", "West Scotland", "East Scotland", "North-west England", "North-east England", "Wales",
    "Midlands and Severn", "East England", "South-west England", "South-east England"];
  const GROUPS = {
    region: ["By region", REGIONS],
    area: ["By size of catchment, km²", ["Under 50", "50 to 200", "200 to 1,000", "Over 1,000"]],
    height: ["By average height, m", ["Under 100", "100 to 200", "200 to 300", "Over 300"]],
  };

  const load = (() => { // each file is fetched once, when it is first needed
    const kept = {};
    return (path) => kept[path] ??= path.endsWith("json") ? d3.json(path) : d3.csv(path, d3.autoType);
  })();
  const byId = (id) => document.getElementById(id);
  const colour = (name) => getComputedStyle(document.body).getPropertyValue(`--${name}`).trim();
  const buttons = [...root.querySelectorAll("[data-question]")];
  const show = byId("ex-show"), when = byId("ex-when");
  const fill = (select, options) => select.replaceChildren(...options.map(([value, text]) => new Option(text, value)));

  const state = {question: "rain", show: 0, when: ""};
  const choice = () => QUESTIONS[state.question][state.show];
  const times = () => choice().kind === "squares" && choice().measure.startsWith("wettest") ? {"All year": "All year"} // found once a year
    : ({catchments: WHEN, squares: SEASONS, decades: PERIODS})[choice().kind];

  function fromAddress() { // for example #years/0/1980s, so that a view can be shared
    const [q, s, w] = decodeURIComponent(location.hash.slice(1)).split("/");
    state.question = q in QUESTIONS ? q : "rain";
    state.show = QUESTIONS[state.question][+s] ? +s : 0;
    state.when = w in times() ? w : Object.keys(times())[0];
  }
  function set(change) {
    Object.assign(state, change);
    if (!(state.when in times())) state.when = Object.keys(times())[0];
    history.replaceState(null, "", `#${state.question}/${state.show}/${encodeURIComponent(state.when)}`);
    draw();
  }

  const signed = (m) => m.endsWith("diff_pct");
  const number = (m) => (v) => v == null || isNaN(v) ? "" : signed(m) ? `${d3.format("+.1f")(v)}%`
    : m === "correlation" ? d3.format(".3f")(v) : `${d3.format(".1f")(v)}%`;
  const unit = (m) => `${MEASURES[m]}${m === "correlation" ? "" : ", %"}`;
  const scale = (m, values) => {
    if (signed(m)) {
      const top = d3.quantile(values.map(Math.abs), 0.96) || 1;
      return {type: "diverging", domain: [-top, top], range: [colour("less"), colour("middle"), colour("more")], interpolate: "rgb", clamp: true};
    }
    return {type: "linear", domain: [d3.quantile(values, 0.03), d3.quantile(values, 0.97)], range: [colour("low"), colour("high")], clamp: true};
  };
  const chartWidth = () => Math.min(520, byId("ex-charts").clientWidth || 520); // narrower on phones, so that the text stays readable
  const style = () => ({fontSize: "13px", background: "none", color: colour("ink"), fontFamily: "inherit"});

  function chart(title, rows, m, selected) { // one line for each group: the median, and the middle 80%
    const f = number(m), ends = [d3.min(rows, (d) => d.tenth), d3.max(rows, (d) => d.ninetieth)];
    return figure(title, Plot.plot({
      width: chartWidth(), height: 44 + 25 * rows.length, marginLeft: 148, marginRight: 16, marginTop: 4, marginBottom: 38, style: style(),
      ariaLabel: `${unit(m)}, ${title.toLowerCase()}`,
      x: {domain: signed(m) ? [Math.min(0, ends[0]), Math.max(0, ends[1])] : ends, nice: true, grid: true, label: unit(m), labelArrow: "none"},
      y: {domain: rows.map((d) => d.label), label: null, tickSize: 0}, r: {type: "identity"},
      marks: [
        signed(m) ? Plot.ruleX([0], {stroke: colour("soft")}) : null,
        Plot.ruleY(rows, {y: "label", x1: "tenth", x2: "ninetieth", stroke: colour("range"), strokeWidth: 5, strokeLinecap: "round"}),
        Plot.dot(rows, {y: "label", x: "median", r: (d) => d.label === selected ? 7 : 5, fill: colour("ink"), stroke: colour("paper"), strokeWidth: 1.5}),
        Plot.tip(rows, Plot.pointerY({y: "label", x: "median", fill: colour("paper"), title: (d) =>
          `${d.label}\nMedian ${f(d.median)}\nMiddle 80%: ${f(d.tenth)} to ${f(d.ninetieth)}`})),
      ],
    }));
  }
  function yearChart(rows, m) {
    const f = number(m), [first, last] = d3.extent(rows, (d) => d.water_year), long = last - first > 20;
    return figure("By region and year", Plot.plot({
      width: chartWidth(), height: 320, marginLeft: 148, marginRight: 18, marginTop: 4, marginBottom: 40, style: style(),
      color: scale(m, rows.map((d) => d.median)), ariaLabel: `${unit(m)}, by region and year`,
      x: {type: "band", domain: d3.range(first, last + 1), ticks: long ? d3.range(1965, last + 1, 10) : d3.range(first, last + 1, 2), tickFormat: "d", tickSize: 3, label: "Year starting in October", labelArrow: "none"},
      y: {domain: REGIONS.filter((r) => rows.some((d) => d.region === r)), label: null, tickSize: 0},
      marks: [
        Plot.cell(rows, {x: "water_year", y: "region", fill: "median", inset: 0.4}),
        Plot.tip(rows, Plot.pointer({x: "water_year", y: "region", fill: colour("paper"), title: (d) =>
          `${d.region}, October ${d.water_year} to September ${d.water_year + 1}\nMedian ${f(d.median)}`})),
      ],
    }), Plot.legend({color: {...scale(m, rows.map((d) => d.median)), label: unit(m)}, style: style(), width: 260}));
  }
  function figure(title, ...parts) {
    const box = document.createElement("figure"), heading = document.createElement("h3");
    box.className = "ex-chart";
    heading.textContent = title;
    box.append(heading, ...parts);
    return box;
  }
  function table(rows, m) {
    const f = number(m), t = d3.create("table").attr("class", "table table-sm");
    t.append("thead").append("tr").selectAll("th").data(["Group", "Median", "Lowest tenth below", "Highest tenth above"]).join("th").text((d) => d);
    t.append("tbody").selectAll("tr").data(rows).join("tr").selectAll("td")
      .data((d) => [d.label, f(d.median), f(d.tenth), f(d.ninetieth)]).join("td").text((d) => d);
    return t.node();
  }

  async function catchmentData(c) {
    const [scores, summary, places] = await Promise.all([`by-catchment/${c.step}-${c.a}-${c.b}`, "agreement-summary", "catchments"].map((f) => load(`results/${f}.csv`)));
    const place = new Map(places.map((d) => [d.gauge, d])), [season, days] = state.when.split("|");
    const same = (d) => d.step === c.step && d.a === c.a && d.b === c.b;
    const now = (d) => d.season === season && d.days === days;
    const mine = summary.filter((d) => same(d) && d.measure === c.measure);
    const groups = {
      when: () => ["By season and type of rain", Object.keys(WHEN).flatMap((k) => mine.filter((d) => d.group === "Everywhere" && `${d.season}|${d.days}` === k)
        .map((d) => ({...d, label: WHEN[k]}))), WHEN[state.when]],
    };
    for (const [g, [title, order]] of Object.entries(GROUPS)) {
      groups[g] = () => [title, mine.filter((d) => d.group === g && now(d)).map((d) => ({...d, label: d.value}))
        .sort((p, q) => order.indexOf(p.label) - order.indexOf(q.label))];
    }
    const all = mine.find((d) => d.group === "Everywhere" && now(d));
    const rows = scores.filter((d) => now(d) && d[c.measure] != null).map((d) => ({...place.get(d.gauge), v: d[c.measure]}));
    return {groups, all: all && {...all, n: all.catchments}, rows, every: rows.map((d) => d.v), thing: "catchments", time: `${WHEN[state.when]}, October 2006 to September 2016`};
  }
  async function squareData(c) {
    const [scores, summary, years] = await Promise.all(["squares", "summary", "years"].map((f) => load(`results/grid/${c.a}-${c.b}-${f}.csv`)));
    const long = c.kind === "decades";
    const now = long ? (d) => d.period === state.when && d.season === "All year" : (d) => d.period === "Main period" && d.season === state.when;
    const mine = summary.filter((d) => d.measure === c.measure), main = mine.filter((d) => d.size_km === 10);
    const all = (d) => d.region === "Everywhere";
    const groups = {
      decade: () => ["By decade", Object.keys(PERIODS).slice(1).map((p) => ({...main.find((d) => all(d) && d.period === p && d.season === "All year"), label: PERIODS[p]})), PERIODS[state.when]],
      when: () => ["By season", main.filter((d) => all(d) && d.period === "Main period").map((d) => ({...d, label: d.season}))
        .sort((p, q) => Object.keys(SEASONS).indexOf(p.label) - Object.keys(SEASONS).indexOf(q.label)), state.when],
      place: () => ["By region", REGIONS.flatMap((r) => main.filter((d) => now(d) && d.region === r).map((d) => ({...d, label: r})))],
      size: () => ["By size of square", mine.filter((d) => now(d) && all(d)).map((d) => ({...d, label: `${d.size_km} km`}))],
      years: () => [null, years.filter((d) => d.measure === c.measure && !all(d))],
    };
    const middle = main.find((d) => now(d) && all(d));
    return {groups, all: middle && {...middle, n: middle.squares}, rows: scores.filter((d) => now(d) && d[c.measure] != null).map((d) => ({...d, v: d[c.measure]})),
      every: scores.map((d) => d[c.measure]).filter((v) => v != null), thing: "squares of 10 km",
      time: long ? `October ${PERIODS[state.when].replace("to ", "to September ")}` : `${state.when}, October 2006 to September 2016`};
  }

  let latest = 0;
  async function draw() {
    const c = choice(), m = c.measure, f = number(m), turn = ++latest;
    for (const b of buttons) b.setAttribute("aria-pressed", b.dataset.question === state.question);
    for (const a of root.querySelectorAll(".answer")) a.hidden = a.id !== `answer-${state.question}`;
    fill(show, QUESTIONS[state.question].map((d, i) => [i, d.name]));
    show.value = state.show;
    fill(when, Object.entries(times()));
    when.value = state.when;
    byId("ex-when-label").textContent = ({catchments: "3. Choose a season or type of rain", squares: "3. Choose a season", decades: "3. Choose the years"})[c.kind];
    const [land, data] = await Promise.all([load("assets/land.json"), c.kind === "catchments" ? catchmentData(c) : squareData(c)]);
    if (turn !== latest) return; // a later choice has been made while the data loaded

    const colours = scale(m, data.every), title = (d) => `${d.name ?? d.region}${d.name ? `\n${d.region}, ${d3.format(",.0f")(d.area_km2)} km²` : ""}\n${MEASURES[m]}: ${f(d.v)}`;
    const mark = c.kind !== "catchments"
      ? Plot.rect(data.rows, {x1: (d) => d.x - 5000, x2: (d) => d.x + 5000, y1: (d) => d.y - 5000, y2: (d) => d.y + 5000, fill: "v"})
      : Plot.dot(data.rows, {x: "x", y: "y", r: 4.3, fill: "v", stroke: colour("soft"), strokeWidth: 0.6});
    byId("ex-map").replaceChildren(Plot.plot({
      width: 480, height: 690, margin: 6, style: {...style(), background: colour("map-sea")}, color: colours, ariaLabel: `Map of ${unit(m)}`,
      projection: {type: "reflect-y", domain: {type: "MultiPoint", coordinates: [[-180000, 0], [660000, 1215000]]}},
      marks: [
        Plot.geo(land, {fill: colour("map-land"), stroke: colour("map-line"), strokeWidth: 0.7}), mark,
        Plot.tip(data.rows, Plot.pointer({x: "x", y: "y", fill: colour("paper"), title})),
      ],
    }));
    byId("ex-key").replaceChildren(Plot.legend({color: {...colours, label: unit(m)}, style: style(), width: 320}));
    byId("ex-key-note").textContent = signed(m) ? `Blue means ${NAMES[c.a]} has more rain than ${NAMES[c.b]}. Orange means it has less.`
      : m === "correlation" ? "1 is perfect agreement." : "0% means identical, and 100% means the two never rain together.";
    byId("ex-now").textContent = data.all ? `${data.time}. Across ${d3.format(",")(data.all.n)} ${data.thing}, the median is ${f(data.all.median)}. `
      + `Eight in ten lie between ${f(data.all.tenth)} and ${f(data.all.ninetieth)}.` : "Too few places to say.";
    const shown = c.charts.map((k) => [k, ...data.groups[k]()]);
    byId("ex-charts").replaceChildren(...shown.map(([k, name, rows, selected]) => k === "years" ? yearChart(rows, m) : chart(name, rows, m, selected)));
    byId("ex-table").replaceChildren(...shown.filter(([k]) => k !== "years").map(([, , rows]) => table(rows, m)));
  }

  for (const b of buttons) b.addEventListener("click", () => set({question: b.dataset.question, show: 0}));
  show.addEventListener("change", () => set({show: +show.value}));
  when.addEventListener("change", () => set({when: when.value}));
  addEventListener("hashchange", () => { fromAddress(); draw(); });
  new MutationObserver(draw).observe(document.body, {attributes: true, attributeFilter: ["class"]});
  fromAddress();
  draw();
})();
