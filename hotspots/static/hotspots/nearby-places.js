(() => {
  "use strict";

  const section = document.getElementById("explore-nearby");
  if (!section) return;

  const controls = section.querySelector(".nearby-controls");
  const categoryButtons = [...section.querySelectorAll("[data-category]")];
  const radius = document.getElementById("nearby-radius");
  const status = document.getElementById("nearby-status");
  const retry = document.getElementById("nearby-retry");
  const results = document.getElementById("nearby-results");
  const list = document.getElementById("nearby-list");
  const source = document.getElementById("nearby-source");
  const mapElement = document.getElementById("nearby-map");
  const mapNotice = document.getElementById("nearby-map-notice");
  const markers = new Map();
  const cards = new Map();
  const categories = { all: "places", cafes: "cafes", libraries: "libraries", bookstores: "bookstores", arts: "gallery and museum venues" };
  let category = "all";
  let map;
  let placeLayer;
  let hotspotMarker;
  let selectedId;
  let controller;
  let requestId = 0;
  let loaded = false;

  controls.hidden = false;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function coordinates(place) {
    if (place.latitude == null || place.longitude == null) return null;
    const latitude = Number(place.latitude);
    const longitude = Number(place.longitude);
    return Number.isFinite(latitude) && Number.isFinite(longitude) && Math.abs(latitude) <= 90 && Math.abs(longitude) <= 180
      ? [latitude, longitude] : null;
  }

  function distanceLabel(distance) {
    return distance < 1000 ? `${Math.round(distance)} m` : `${(distance / 1000).toFixed(1)} km`;
  }

  function externalLink(label, href) {
    try {
      const url = new URL(href);
      if (!["http:", "https:"].includes(url.protocol)) return null;
      const link = element("a", "", `${label} ↗`);
      link.href = url.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.setAttribute("aria-label", `${label} (opens in a new tab)`);
      return link;
    } catch {
      return null;
    }
  }

  function showMapNotice(message) {
    mapNotice.textContent = message;
    mapNotice.hidden = false;
  }

  function prepareMap(hotspot) {
    const origin = coordinates(hotspot);
    if (!origin || !window.L) {
      mapElement.hidden = true;
      showMapNotice("The nearby map is unavailable. You can still browse the places and directions below.");
      return;
    }
    mapElement.hidden = false;
    if (!map) {
      map = L.map(mapElement, { scrollWheelZoom: false, zoomControl: true, attributionControl: true });
      map.zoomControl.setPosition("bottomright");
      placeLayer = L.layerGroup().addTo(map);
      if (mapElement.dataset.tileUrl) {
        L.tileLayer(mapElement.dataset.tileUrl, {
          attribution: mapElement.dataset.tileAttribution,
          maxZoom: 19,
        }).on("tileerror", () => {
          showMapNotice("Some map tiles could not load. Place details and directions are still available.");
        }).addTo(map);
      } else {
        showMapNotice("Map tiles are unavailable. Place details and directions are still available.");
      }
    }
    if (hotspotMarker) map.removeLayer(hotspotMarker);
    const icon = L.divIcon({ className: "nearby-hotspot-marker", html: '<span class="nearby-marker-pin">W</span>', iconSize: [33, 33], iconAnchor: [16, 16] });
    hotspotMarker = L.marker(origin, { icon, title: `Wi-Fi hotspot: ${hotspot.name}`, alt: `Wi-Fi hotspot: ${hotspot.name}`, zIndexOffset: 1000 })
      .bindPopup(element("strong", "nearby-popup-title", `Wi-Fi hotspot: ${hotspot.name}`))
      .addTo(map);
    map.setView(origin, { 500: 16, 1000: 15, 2000: 14, 5000: 13, 10000: 12 }[radius.value]);
    map.invalidateSize();
  }

  function selectPlace(id, fromMap = false) {
    if (selectedId) {
      cards.get(selectedId)?.classList.remove("is-selected");
      cards.get(selectedId)?.querySelector("button").setAttribute("aria-pressed", "false");
      markers.get(selectedId)?.getElement()?.classList.remove("is-selected");
    }
    selectedId = id;
    const card = cards.get(id);
    const marker = markers.get(id);
    card.classList.add("is-selected");
    card.querySelector("button").setAttribute("aria-pressed", "true");
    marker?.getElement()?.classList.add("is-selected");
    if (marker && !fromMap) {
      map.panTo(marker.getLatLng(), { animate: false });
      marker.openPopup();
    }
    if (fromMap) {
      const bounds = card.getBoundingClientRect();
      const listBounds = list.getBoundingClientRect();
      if (bounds.top < listBounds.top || bounds.bottom > listBounds.bottom) list.scrollTop += bounds.top - listBounds.top;
    }
  }

  function addPlace(place, index, hotspot) {
    const number = String(index + 1);
    const card = element("li", "nearby-place");
    const heading = element("div", "nearby-place-heading");
    const badge = element("span", "nearby-place-number", number);
    badge.setAttribute("aria-hidden", "true");
    const title = element("h3");
    const button = element("button", "nearby-place-select", place.name);
    button.type = "button";
    button.setAttribute("aria-pressed", "false");
    button.setAttribute("aria-label", `Select ${place.name} on the nearby map`);
    button.addEventListener("click", () => selectPlace(place.id));
    title.append(button);
    heading.append(badge, title);
    card.append(heading, element("p", "nearby-place-meta", `${place.category_label} · ${distanceLabel(place.distance_m)} straight-line`));
    card.append(element("p", "nearby-place-address", place.address || "Address not listed"));
    if (place.opening_hours) card.append(element("p", "nearby-place-hours", `Listed hours: ${place.opening_hours}`));
    const links = element("div", "nearby-place-links");
    const website = externalLink("Website", place.website);
    if (website) links.append(website);
    const osmDetails = externalLink("OSM details", place.osm_url);
    if (osmDetails) links.append(osmDetails);
    const origin = coordinates(hotspot);
    const destination = coordinates(place);
    if (origin && destination) {
      const directions = new URL("https://www.google.com/maps/dir/");
      directions.search = new URLSearchParams({ api: "1", origin: origin.join(","), destination: destination.join(","), travelmode: "walking" });
      const link = externalLink("Directions", directions.href);
      link.setAttribute("aria-label", `Walking directions from this hotspot to ${place.name} on Google Maps (opens in a new tab)`);
      links.append(link);
    }
    card.append(links);
    cards.set(place.id, card);
    list.append(card);
    if (map && destination) {
      const icon = L.divIcon({ className: "nearby-marker", html: `<span class="nearby-marker-pin">${number}</span>`, iconSize: [29, 29], iconAnchor: [14, 14] });
      const popup = element("div");
      popup.append(element("strong", "nearby-popup-title", place.name), element("p", "nearby-popup-meta", `${place.category_label} · ${distanceLabel(place.distance_m)} straight-line`));
      const marker = L.marker(destination, { icon, title: `${number}. ${place.name}`, alt: `${number}. ${place.name}`, keyboard: true, riseOnHover: true })
        .bindPopup(popup)
        .on("click", () => selectPlace(place.id, true))
        .addTo(placeLayer);
      markers.set(place.id, marker);
    }
  }

  function render(data) {
    const places = [...data.places].sort((a, b) => a.distance_m - b.distance_m);
    const radiusLabel = distanceLabel(Number(radius.value));
    results.hidden = false;
    results.classList.toggle("is-empty", !places.length);
    prepareMap(data.hotspot);
    places.forEach((place, index) => addPlace(place, index, data.hotspot));
    if (map && markers.size) {
      map.fitBounds(L.featureGroup([hotspotMarker, ...markers.values()]).getBounds(), { padding: [35, 35], maxZoom: 17 });
    }
    if (!data.has_data) {
      status.textContent = "Nearby place data is not available yet. Please try again later.";
    } else if (!places.length) {
      status.textContent = `No ${categories[category]} found within ${radiusLabel}. Try another category or a larger radius.`;
    } else {
      const count = data.total_count > places.length ? `Showing ${places.length} of ${data.total_count} places` : `${places.length} place${places.length === 1 ? "" : "s"}`;
      status.textContent = `${count} within ${radiusLabel} · nearest first. Select a place name or map marker to highlight it.`;
    }
    const acquired = data.source?.acquired_at ? new Date(data.source.acquired_at) : null;
    document.getElementById("nearby-acquired").textContent = acquired && !Number.isNaN(acquired.getTime())
      ? ` · Acquired ${acquired.toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric", timeZone: "UTC" })}` : "";
    source.hidden = false;
  }

  async function loadPlaces() {
    const currentRequest = ++requestId;
    controller?.abort();
    controller = new AbortController();
    loaded = false;
    selectedId = null;
    list.replaceChildren();
    cards.clear();
    markers.clear();
    placeLayer?.clearLayers();
    results.hidden = true;
    source.hidden = true;
    retry.hidden = true;
    status.textContent = "Loading nearby places…";
    const url = new URL(section.dataset.placesUrl, window.location.origin);
    url.search = new URLSearchParams({ category, radius: radius.value });
    try {
      const response = await fetch(url, { signal: controller.signal, headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error("Places request failed");
      const data = await response.json();
      if (currentRequest !== requestId) return;
      if (!Array.isArray(data.places) || !data.hotspot) throw new Error("Invalid places response");
      render(data);
      loaded = true;
    } catch (error) {
      if (error.name === "AbortError" || currentRequest !== requestId) return;
      results.hidden = true;
      status.textContent = "Nearby places could not be loaded. Please try again.";
      retry.hidden = false;
    } finally {
      if (currentRequest === requestId) controller = null;
    }
  }

  categoryButtons.forEach((button) => button.addEventListener("click", () => {
    if (category === button.dataset.category) return;
    category = button.dataset.category;
    categoryButtons.forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
    loadPlaces();
  }));
  radius.addEventListener("change", loadPlaces);
  retry.addEventListener("click", loadPlaces);
  section.addEventListener("toggle", () => {
    if (section.open) {
      if (!loaded) loadPlaces();
      else map?.invalidateSize();
    } else if (controller) {
      ++requestId;
      controller.abort();
      controller = null;
    }
  });
  function openFromHash() {
    if (window.location.hash === "#explore-nearby") section.open = true;
  }
  window.addEventListener("hashchange", openFromHash);
  openFromHash();
})();
