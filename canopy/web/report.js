"use strict";
const {data, exposure} = JSON.parse(document.getElementById("source").textContent);
const versions = data.versions || [{deployment:"Audit", audit:data}];
const $ = id => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const append = (parent, ...nodes) => {
  parent.append(...nodes);
  return parent;
};
const panel = title => append(el("section", undefined, "panel"), el("h2", title));
const format = url => url.replace(/^https?:\/\/[^/]+/, "");
const label = rule => rule[0].toUpperCase() + rule.slice(1).replaceAll("-", " ");
const select = (options, name) => {
  const list = el("select");
  list.setAttribute("aria-label", name);
  for (const option of options) list.append(el("option", option));
  return list;
};
let tab = "Overview";
let index = 0;
let raw, report;
const dialog = $("detail");
function show(title, ...nodes) {
  $("detail-title").textContent = title;
  $("detail-content").replaceChildren(...nodes);
  dialog.showModal();
}
$("close").onclick = () => dialog.close();
const json = value => el("pre", JSON.stringify(value, null, 2));
function table(headers, rows) {
  const node = el("table");
  const head = append(el("tr"), ...headers.map(h => el("th", h)));
  node.append(append(el("thead"), head));
  const body = el("tbody");
  for (const row of rows) body.append(append(el("tr"), ...row.map(v => el("td", v ?? "Missing"))));
  return append(node, body);
}
function trace(ids) {
  const events = ids ? ids.map(i => raw.trace[i]) : raw.trace;
  return table(["ID", "Route", "Kind", "Result", "Rule line"], events.map(e =>
    [e.id, format(e.url), e.kind, e.reason || e.error || e.status, e.line || "Default"]));
}
$("budget").onclick = () => show("Request trace", json(raw.budget), trace());
function routeDetail(url) {
  const page = raw.pages[url];
  show(format(url), el("p", url), trace([page.trace]), el("h3", "Graph"), json(report.routes[url]),
    el("h3", "Response and DOM observations"), json(page));
}
function issueButton(issue) {
  const node = el("button", undefined, "issue");
  const names = issue.urls.map(format).join(", ");
  append(node, el("span", issue.priority, "priority"),
    append(el("span"), el("strong", label(issue.rule)), el("br"), el("small", names)), el("span", "›"));
  node.onclick = () => show(label(issue.rule), el("p", issue.action), el("p", names, "muted"),
    trace(issue.trace), ...issue.urls.filter(url => raw.pages[url]).map(url => json(raw.pages[url])));
  return node;
}
function metrics() {
  const requests = Object.values(raw.budget).reduce((n, b) => n + b.requests, 0);
  const fields = [["Reachable eligible", report.eligible], ["Reachable routes", report.reachable],
                  ["Findings", report.issues.length], ["HTTP requests", requests]];
  const node = el("div", undefined, "panel metrics");
  for (const [name, count] of fields)
    node.append(append(el("div", undefined, "metric"), el("small", name), el("strong", count)));
  return node;
}
function drawGraph(canvas) {
  const rows = Object.entries(report.routes);
  const nodes = rows.slice(0, 60);
  const ratio = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  canvas.width = w * ratio;
  canvas.height = h * ratio;
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  const layers = new Map(), points = new Map();
  const max = Math.min(5, Math.max(0, ...nodes.map(([, r]) => r.depth || 0)));
  for (const [url, row] of nodes) {
    const layer = row.depth === null ? max + 1 : Math.min(row.depth, max);
    if (!layers.has(layer)) layers.set(layer, []);
    layers.get(layer).push(url);
  }
  const columns = [...layers.keys()].sort((a,b) => a-b);
  for (const [depth, urls] of layers) {
    const x = 35 + (w - 76) * columns.indexOf(depth) / Math.max(1, columns.length - 1);
    urls.forEach((url, i) => points.set(url, [x, (i + 1) * h / (urls.length + 1)]));
  }
  ctx.strokeStyle = "#afc1b5";
  for (const [url, [x,y]] of points) {
    const page = raw.pages[url], view = page.rendered || page.static;
    const destinations = page.redirect ? [page.redirect] :
      view?.flags.includes("nofollow") ? [] : (view?.edges.link || []);
    for (const to of destinations) {
      if (!points.has(to)) continue;
      const [a,b] = points.get(to);
      ctx.beginPath();
      ctx.moveTo(x,y);
      ctx.bezierCurveTo((x+a)/2,y,(x+a)/2,b,a,b);
      ctx.stroke();
    }
  }
  ctx.font = "12px system-ui";
  ctx.textAlign = "center";
  for (const [url, [x,y]] of points) {
    const row = report.routes[url];
    ctx.fillStyle = row.eligible ? "#1b6650" : row.depth === null ? "#97aba2" : "#ce713f";
    ctx.beginPath();
    ctx.arc(x,y,6+Math.min(8,row.mass*30),0,Math.PI*2);
    ctx.fill();
    ctx.fillStyle = "#213a32";
    if (nodes.length <= 22) ctx.fillText(format(url).slice(0,14),x,y+27,Math.max(54,w/columns.length));
  }
  canvas.onclick = event => {
    for (const [url, [x,y]] of points)
      if (Math.hypot(event.offsetX-x,event.offsetY-y) < 16) return routeDetail(url);
  };
}
function overview() {
  const graph = panel("Navigation");
  const canvas = el("canvas");
  canvas.setAttribute("aria-label", "Route links by depth. See Routes for the full table.");
  const legend = el("div", undefined, "legend");
  for (const [text, color] of [["Eligible","#1b6650"],["Excluded","#ce713f"],["Unreachable","#97aba2"]]) {
    const dot = el("i", undefined, "dot");
    dot.style.background = color;
    legend.append(append(el("span"), dot, document.createTextNode(text)));
  }
  append(graph, el("p", "Node size reflects link distribution. Select a route for details.", "muted"), canvas, legend);
  if (Object.keys(raw.pages).length > 60) graph.append(el("p", "First 60 routes shown.", "muted"));
  const findings = panel("Priority findings");
  const filter = select(["All findings", ...new Set(report.issues.map(i => label(i.rule)))], "Filter findings");
  const list = el("div");
  const draw = () => {
    const matches = report.issues.filter(i => filter.selectedIndex === 0 || filter.value === label(i.rule));
    list.replaceChildren(...matches.slice(0,100).map(issueButton));
    if (!matches.length) list.append(el("p", "No findings."));
    if (matches.length > 100) list.append(el("p", "First 100 matches shown.", "muted"));
  };
  filter.onchange = draw;
  draw();
  append(findings, append(el("div", undefined, "toolbar"), filter, el("small", "Priority score")), list);
  $("content").append(metrics(), append(el("div", undefined, "grid"), graph, findings));
  drawGraph(canvas);
  window.onresize = () => drawGraph(canvas);
}
function routes() {
  const box = panel("Route inventory");
  const input = el("input");
  input.placeholder = "Filter by path";
  input.setAttribute("aria-label", "Filter by path");
  const filter = select(["All routes", "Eligible", "Excluded", "Unreachable"], "Filter by eligibility");
  const list = el("div");
  const next = el("button", "Show more", "outlined");
  let limit = 100;
  function draw() {
    const rows = Object.entries(report.routes).filter(([url, row]) => url.includes(input.value)
      && [true, row.eligible, !row.eligible && row.depth !== null, row.depth === null][filter.selectedIndex]);
    list.replaceChildren();
    for (const [url, row] of rows.slice(0,limit)) {
      const node = el("button", undefined, "route");
      append(node, el("strong", format(url)), el("span", row.eligible ? "Eligible" : row.reasons.join(", "),
        row.eligible ? "good" : "warn"), el("span", raw.pages[url].status ?? "Denied"),
        el("span", row.incoming), el("span", (row.mass*100).toFixed(2)+"%"));
      node.onclick = () => routeDetail(url);
      list.append(node);
    }
    next.hidden = rows.length <= limit;
  }
  next.onclick = () => {limit += 100;draw()};
  input.oninput = filter.onchange = () => {limit = 100;draw()};
  draw();
  append(box, append(el("div", undefined, "toolbar"), input, filter),
    append(el("div", undefined, "route muted"), ...["Route","Eligibility","HTTP","Inbound","Link share"].map(s=>el("span",s))),
    list,next);
  $("content").append(box);
}
function changes() {
  const box = panel("Deployment replay");
  if (!data.transitions) box.append(el("p", "A second audit is required for a measured comparison."));
  for (const [i, transition] of (data.transitions || []).entries()) {
    const {predicted, observed} = transition;
    const title = versions[i].deployment + " → " + versions[i+1].deployment;
    const before = append(el("div"), el("h3", title), json(predicted.patches));
    const after = append(el("div"), el("h3", "Measured after re-crawl"),
      el("p", "Eligible routes "+observed.eligible_before+" → "+observed.eligible_after+
        " · Predicted "+predicted.delta.eligible_after, "good"),
      el("p", "Changed responses "+observed.changed_responses.map(format).join(", ")),
      el("p", "Newly eligible "+(observed.eligibility_gains?.map(format).join(", ") || "none")+
        " · Lost "+(observed.eligibility_losses?.map(format).join(", ") || "none")),
      el("p", "Changed rendered DOM "+(observed.changed_dom?.map(format).join(", ") || "none")),
      el("p", "Discovered "+(observed.added.map(format).join(", ") || "none")+
        " · Removed "+(observed.removed.map(format).join(", ") || "none")));
    box.append(append(el("div",undefined,"change"),before,after));
  }
  $("content").append(box);
}
function search() {
  const box = panel("Daily search exposure");
  if (!exposure) box.append(el("p","No Search Console observations attached."));
  else {
    box.append(el("p",exposure.source+" · Missing observations are shown as gaps.", "muted"));
    const canvas = el("canvas");
    box.append(canvas);
    $("content").append(box);
    canvas.width = canvas.clientWidth;
    canvas.height = 220;
    const ctx = canvas.getContext("2d");
    const peak = Math.max(1,...exposure.days.map(d=>d.impressions || 0));
    const width = canvas.width/exposure.days.length;
    const releases = [...new Set(exposure.days.map(d=>d.deployment))];
    const colors = ["#1b6650","#b3582f","#546a97","#9a7c31"];
    const legend = el("div",undefined,"legend");
    releases.forEach((name,i)=>{
      const swatch = el("i",undefined,"dot");
      swatch.style.background = colors[i%colors.length];
      legend.append(append(el("span"),swatch,document.createTextNode(name || "Unassigned")));
    });
    box.append(legend);
    exposure.days.forEach((day,i)=>{
      if (day.impressions === null) return;
      const h = day.impressions/peak*180;
      ctx.fillStyle = colors[releases.indexOf(day.deployment)%colors.length];
      ctx.fillRect(i*width,200-h,Math.max(1,width-2),Math.max(h,1));
    });
    if (exposure.seasonality) {
      const weekdays = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"];
      box.append(el("h3","Observed weekly click distribution"),
        table(["Weekday","Days","Lower quartile","Median","Upper quartile"],
              exposure.seasonality.map(r=>[weekdays[r.weekday],r.observations,r.q1,r.median,r.q3])));
    }
    box.append(table(["Date","Deployment","Clicks","Impressions","Position"],
      exposure.days.map(row=>[row.date,row.deployment,row.clicks,row.impressions,row.position])));
  }
  if (!exposure) $("content").append(box);
}
function render() {
  window.onresize = null;
  ({snapshot:raw, report} = versions[index].audit);
  $("content").replaceChildren();
  $("title").textContent = tab === "Overview" ? "Crawl overview" : tab;
  $("site").textContent = raw.origins.join(" · ")+"  /  "+(raw.limits.render ? "Rendered" : "Static")+
    "  /  "+raw.finished.slice(0,10);
  for (const button of document.querySelectorAll("nav button")) {
    button.setAttribute("aria-current", button.dataset.tab === tab);
  }
  ({Overview:overview, Routes:routes, Changes:changes, Exposure:search})[tab]();
}
for (const version of versions) $("deployment").append(el("option",version.deployment));
$("deployment").onchange = () => { index = $("deployment").selectedIndex; render() };
for (const button of document.querySelectorAll("nav button"))
  button.onclick = () => {tab=button.dataset.tab; render()};
render();
