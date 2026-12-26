const $ = id => document.getElementById(id);
let data;
function surface(ts) {
  const all = data.slices.filter(s => s.ts === ts);
  if (all.length < 2) return Plotly.purge("surface");
  const ks = all.flatMap(s => s.points.map(p => p.k)), lo = Math.min(...ks), hi = Math.max(...ks);
  const k = Array.from({length: 50}, (_, i) => lo + (hi - lo) * i / 49);
  const w = (s, x) => { const [a, b, rho, m, sig] = s.params; return a + b * (rho * (x - m) + Math.hypot(x - m, sig)); };
  const days = [], z = [];
  all.slice(1).forEach((far, j) => {
    const near = all[j];
    for (let i = j ? 1 : 0; i <= 15; i++) {
      const u = i / 15, T = near.T + u * (far.T - near.T);
      days.push(365 * T);
      z.push(k.map(x => Math.sqrt(((1 - u) * w(near, x) + u * w(far, x)) / T)));
    }
  });
  Plotly.newPlot("surface", [{type: "surface", x: k.map(v => 100 * v), y: days, z, colorscale: "Viridis"}],
    {title: "Volatility surface", scene: {xaxis: {title: "Log-moneyness (%)"}, yaxis: {title: "Days"}, zaxis: {title: "IV", tickformat: ".0%"}}}, {responsive: true});
}
function show() {
  const s = data.slices[$("pick").value], x = s.points.map(p => p.strike);
  Plotly.newPlot("plot", [
    {x, y: s.points.map(p => p.iv), mode: "markers", name: "Market"},
    {x, y: s.points.map(p => p.fit), mode: "lines", name: "SVI fit"}],
    {xaxis: {title: "Strike"}, yaxis: {title: "Implied volatility", tickformat: ".1%"}}, {responsive: true});
  surface(s.ts);
  const b = data.backtest;
  $("info").textContent = `Forward ${s.forward.toFixed(1)}. Fit error ${(100 * s.rmse).toFixed(2)} vol points. ` +
    `Arbitrage: ${s.violations.join(", ") || "none on the test grid"}. Backtest trades: ${b.trades}` +
    (b.trades ? `, mean P&L ${b.mean_pnl.toFixed(2)}.` : ".");
  $("flags").replaceChildren();
  [["Strike", "Type", "Side", "Bid", "Ask", "Model"],
   ...s.flags.map(f => [f.strike, f.type, f.side, f.bid, f.ask, f.model.toFixed(2)])].forEach(r => {
    const tr = $("flags").insertRow();
    r.forEach(v => tr.insertCell().textContent = v);
  });
}
$("run").onclick = async () => {
  const file = $("file").files[0];
  if (!file) return $("msg").textContent = "Choose a CSV file first.";
  $("msg").textContent = "Fitting...";
  try {
    const res = await fetch("/api/runs", {method: "POST", headers: {"X-API-Key": $("key").value, "Content-Type": "text/csv"}, body: file});
    const body = await res.json();
    if (!res.ok) throw new Error(body.detail);
    data = body;
    $("pick").replaceChildren(...data.slices.map((s, i) => new Option(`${s.ts} | expiry ${s.expiry}`, i)));
    $("pick").hidden = false;
    $("msg").textContent = `Saved as run ${data.id}.`;
    show();
  } catch (e) { $("msg").textContent = e.message; }
};
$("pick").onchange = show;
