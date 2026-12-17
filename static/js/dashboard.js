// Restores the original bedroom donut, linked price scatter, and listing map.
"use strict";

const dashboard = document.getElementById("dashboard");
const dollars = new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD", maximumFractionDigits: 0
});

function detailUrl(condo) {
  return dashboard.dataset.details.replace(/0$/, String(condo.mlsnum));
}

function showError(message) {
  const alert = document.getElementById("chart-error");
  alert.textContent = message;
  alert.hidden = false;
}

function drawPrices(condos) {
  const svg = d3.select("#scatterChart");
  const width = 440, height = 250;
  const margin = {top: 11, right: 17, bottom: 42, left: 57};
  // Use the same price domain for every selection so a point never changes meaning.
  const prices = condos.flatMap(d => [d.predicted_price, d.list_price]);
  const domain = [Math.min(0, d3.min(prices)), Math.max(1, d3.max(prices))];
  const x = d3.scaleLinear().domain(domain).nice(4).range([margin.left, width - margin.right]);
  const y = x.copy().range([height - margin.bottom, margin.top]);
  const tick = value => "$" + d3.format("~s")(value);
  svg.append("g").attr("transform", "translate(0," + y.range()[0] + ")")
    .call(d3.axisBottom(x).ticks(4).tickFormat(tick).tickSizeOuter(0));
  svg.append("g").attr("transform", "translate(" + margin.left + ",0)")
    .call(d3.axisLeft(y).ticks(4).tickFormat(tick)
      .tickSize(-(width - margin.left - margin.right)).tickSizeOuter(0));
  svg.append("text").attr("class", "axis-title").attr("text-anchor", "middle")
    .attr("x", (margin.left + width - margin.right) / 2).attr("y", height - 4)
    .text("Archived predicted price");
  svg.append("text").attr("class", "axis-title").attr("text-anchor", "middle")
    .attr("transform", "rotate(-90)").attr("x", -(y.range()[0] + y.range()[1]) / 2)
    .attr("y", 13).text("Asking price");
  const radius = d3.scaleSqrt().domain([0, Math.max(1, d3.max(condos, d => d.baths))]).range([2.3, 6.3]);
  const layer = svg.append("g");

  return function updateScatter(beds) {
    const visible = beds === null ? condos : condos.filter(d => d.beds === beds);
    const links = layer.selectAll("a").data(visible, d => d.mlsnum).join(enter => {
      const link = enter.append("a").attr("href", detailUrl)
        .attr("aria-label", d => "MLS " + d.mlsnum + ", asking " + dollars.format(d.list_price));
      link.append("title").text(d => "MLS " + d.mlsnum + "\nAsking " + dollars.format(d.list_price)
        + "\nArchived prediction " + dollars.format(d.predicted_price) + "\n" + d.baths + " baths");
      link.append("circle").attr("class", "bubble")
        .attr("cx", d => x(d.predicted_price)).attr("cy", d => y(d.list_price))
        .attr("r", d => radius(d.baths)).attr("fill-opacity", .65)
        .attr("stroke", "#fff").attr("stroke-width", .7);
      return link;
    });
    links.select("circle").attr("fill", beds === null ? "#167278" : "#a34b29");
    const subset = beds === null ? "" : " with " + beds + (beds === 1 ? " bedroom" : " bedrooms");
    document.getElementById("scatter-caption").textContent = visible.length
      + (visible.length === 1 ? " listing" : " listings") + subset + " · Larger dots have more bathrooms.";
  };
}

function drawBedrooms(condos, updateScatter) {
  const counts = d3.rollups(condos, rows => rows.length, d => d.beds).sort((a, b) => a[0] - b[0]);
  const colors = d3.scaleOrdinal(counts.map(d => d[0]), ["#6e3535", "#c45a28", "#e58a49", "#efb982", "#8a997d"]);
  const chart = d3.select("#donutChart").append("g").attr("transform", "translate(90,90)");
  const segments = chart.selectAll("path")
    .data(d3.pie().sort(null).value(d => d[1])(counts)).join("path")
    .attr("d", d3.arc().innerRadius(59).outerRadius(84).padAngle(.018))
    .attr("fill", d => colors(d.data[0])).on("click", (_, d) => select(d.data[0]));
  segments.append("title").text(d => d.data[0] + " beds · " + d.data[1] + " listings");
  const value = chart.append("text").attr("text-anchor", "middle").attr("y", 4).attr("class", "donut-value");
  chart.append("text").attr("text-anchor", "middle").attr("y", 23).attr("class", "donut-unit").text("listings");

  const buttons = d3.select("#bedroom-filters").selectAll("button").data(counts).join("button")
    .attr("type", "button").attr("class", "bed-filter").on("click", (_, d) => select(d[0]));
  buttons.append("span").attr("class", "swatch").style("background-color", d => colors(d[0]));
  buttons.append("span").text(d => d[0] + (d[0] === 1 ? " bedroom" : " bedrooms"));
  buttons.append("span").attr("class", "quantity").text(d => d[1]);

  let selected = null;
  const reset = document.getElementById("clear-filter");
  reset.addEventListener("click", () => select(null));
  function select(beds) {
    selected = selected === beds ? null : beds;
    buttons.attr("aria-pressed", d => d[0] === selected);
    segments.attr("opacity", d => selected === null || d.data[0] === selected ? 1 : .35);
    value.text(selected === null ? condos.length : counts.find(d => d[0] === selected)[1]);
    reset.hidden = selected === null;
    updateScatter(selected);
  }
  select(null);
}

function listingPopup(group) {
  const popup = document.createElement("div");
  for (const condo of group) {
    const row = document.createElement("p");
    const link = document.createElement("a");
    link.href = detailUrl(condo);
    link.textContent = "MLS " + condo.mlsnum + " · View details";
    row.append(link, document.createElement("br"), dollars.format(condo.list_price)
      + " · " + condo.beds + " beds · " + condo.baths + " baths");
    popup.append(row);
  }
  return popup;
}

async function drawMap(condos) {
  const map = L.map("station-map", {minZoom: 7, maxZoom: 17, scrollWheelZoom: false});
  const local = L.layerGroup().addTo(map);
  const streets = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 17, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
  });
  L.control.layers({"County map (offline)": local, "Street map (online)": streets}).addTo(map);
  L.control.scale({imperial: true, metric: false}).addTo(map);

  // Two of the archived listings share coordinates. Keep both detail links available.
  const groups = d3.groups(condos, d => [d.display_y, d.display_x].join(","));
  const bounds = L.latLngBounds([]);
  const point = L.divIcon({className: "condo-marker", iconSize: [13,13], iconAnchor: [6.5,6.5]});
  for (const [, group] of groups) {
    const position = [group[0].display_y, group[0].display_x];
    const title = group.map(d => "MLS " + d.mlsnum).join(", ");
    L.marker(position, {icon: point, title, alt: title}).addTo(map).bindPopup(() => listingPopup(group));
    bounds.extend(position);
  }
  map.fitBounds(bounds, {padding: [18,18], maxZoom: 12});

  for (const [name, lat, lon] of [
    ["Boston", 42.36, -71.06], ["Worcester", 42.26, -71.80],
    ["Springfield", 42.10, -72.59], ["Lowell", 42.63, -71.32], ["Providence", 41.82, -71.41]
  ]) {
    L.marker([lat, lon], {interactive: false, keyboard: false, zIndexOffset: -1000,
      icon: L.divIcon({className: "place-label", html: name, iconSize: null, iconAnchor: [-8, -4]})
    }).addTo(local);
  }

  try {
    const counties = await d3.json(dashboard.dataset.boundaries);
    L.geoJSON(counties, {interactive: false, style: {
      color: "#a8b4ad", weight: 1, fillColor: "#eeefe5", fillOpacity: 1
    }, attribution: 'Boundaries: <a href="https://www.census.gov/geographies/mapping-files/time-series/geo/carto-boundary-file.html">U.S. Census Bureau</a>'}).addTo(local);
  } catch {
    showError("County boundaries could not load. The location markers are still available.");
  }
}

async function loadListings() {
  try {
    const {condos} = await d3.json(dashboard.dataset.listings);
    document.getElementById("station-count").textContent = condos.length + " listings";
    if (!condos.length) {
      showError("There are no listings to display.");
      return;
    }
    drawBedrooms(condos, drawPrices(condos));
    await drawMap(condos);
  } catch {
    document.getElementById("station-count").textContent = "Unavailable";
    showError("The listings could not load. Reload this page to try again.");
  }
}
loadListings();
