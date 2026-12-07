(() => {
  "use strict";

  const dataElement = document.getElementById("map-data");
  const mapElement = document.getElementById("hotspot-map");
  if (!dataElement || !mapElement) return;

  const profileOnly = mapElement.dataset.profileOnly === "true";
  const parsed = JSON.parse(dataElement.textContent);
  const hotspots = (Array.isArray(parsed) ? parsed : [parsed]).filter(Boolean);
  const originElement = document.getElementById("search-origin");
  const searchOrigin = originElement ? JSON.parse(originElement.textContent) : null;
  const chooser = document.getElementById("hotspot-select");
  const notice = document.getElementById("map-notice");
  const markers = new Map();
  let map;
  let selectedMarker;
  let clusterLayer;

  function showNotice(message) {
    if (!notice) return;
    notice.textContent = message;
    notice.hidden = false;
  }

  function setText(id, value, fallback = "Not provided") {
    const element = document.getElementById(id);
    if (element) element.textContent = value || fallback;
  }

  function selectHotspot(hotspot, panToMarker = false) {
    if (!profileOnly) {
      setText("preview-name", hotspot.name);
      setText("preview-location", hotspot.location, "Location details not provided");
      setText("preview-borough", hotspot.borough);
      setText("preview-provider", hotspot.provider);
      setText("preview-type", hotspot.location_type);
      setText("preview-access", hotspot.access_type);
      setText("preview-ssid", hotspot.ssid);
      const distance = document.getElementById("preview-distance");
      if (distance) {
        const hasDistance = typeof hotspot.distance_miles === "number";
        distance.hidden = !hasDistance;
        distance.textContent = hasDistance ? searchOrigin
          ? `${hotspot.distance_m < 1000 ? `${hotspot.distance_m} m` : `${(hotspot.distance_m / 1000).toFixed(1)} km`} from the search center`
          : `${hotspot.distance_miles.toFixed(1)} mi from you` : "";
      }
      document.getElementById("preview-profile-link").href = hotspot.profile_url;
      let nearbyLink = document.getElementById("preview-nearby-link");
      if (!nearbyLink) {
        nearbyLink = document.createElement("a");
        nearbyLink.id = "preview-nearby-link";
        nearbyLink.className = "text-link";
        nearbyLink.textContent = "Explore nearby";
        const nearbyRow = document.createElement("p");
        nearbyRow.className = "section-description";
        nearbyRow.append(nearbyLink);
        document.getElementById("preview-profile-link").after(nearbyRow);
      }
      nearbyLink.href = `${hotspot.profile_url}#explore-nearby`;
      if (chooser) chooser.value = String(hotspot.id);

      const rating = document.getElementById("preview-rating");
      rating.replaceChildren();
      if (hotspot.rating_count && hotspot.average_rating !== null) {
        const star = document.createElement("span");
        star.className = "star";
        star.setAttribute("aria-hidden", "true");
        star.textContent = "★ ";
        rating.append(star, `${Number(hotspot.average_rating).toFixed(1)} / 5`);
        const count = document.createElement("span");
        count.className = "rating-count";
        count.textContent = `(${hotspot.rating_count} rating${hotspot.rating_count === 1 ? "" : "s"})`;
        rating.append(count);
      } else {
        rating.textContent = "No ratings yet";
      }
      document.getElementById("preview-demo-label").hidden = !hotspot.has_demo_reviews;
    }

    if (selectedMarker?.getElement()) selectedMarker.getElement().classList.remove("is-selected");
    selectedMarker = markers.get(String(hotspot.id));
    if (selectedMarker?.getElement()) selectedMarker.getElement().classList.add("is-selected");
    if (map && selectedMarker && panToMarker) {
      const target = selectedMarker;
      map.setView(target.getLatLng(), Math.max(map.getZoom(), 14), { animate: false });
      // A clustered marker has no element until its cluster opens, so reveal it first.
      if (clusterLayer) clusterLayer.zoomToShowLayer(target, () => target.openPopup());
      else target.openPopup();
    }
  }

  if (chooser) {
    chooser.addEventListener("change", () => {
      const hotspot = hotspots.find((item) => String(item.id) === chooser.value);
      if (hotspot) selectHotspot(hotspot, true);
    });
  }
  document.documentElement.classList.add("js");

  if (!window.L) {
    showNotice("The map could not load. Choose a hotspot or browse the profiles below to view its details.");
    if (hotspots[0]) selectHotspot(hotspots[0]);
    return;
  }

  map = L.map(mapElement, { scrollWheelZoom: false, zoomControl: true, attributionControl: true });
  map.zoomControl.setPosition("bottomright");
  if (mapElement.dataset.tileUrl) {
    L.tileLayer(mapElement.dataset.tileUrl, {
      attribution: mapElement.dataset.tileAttribution,
      maxZoom: 19,
    }).on("tileerror", () => {
      showNotice("Some map tiles could not load. You can still choose a hotspot and open its profile.");
    }).addTo(map);
  } else {
    showNotice("Map tiles are unavailable. Hotspot locations and profiles are still available.");
  }

  const icon = L.divIcon({ className: "hotspot-marker", html: '<span class="map-pin"></span>', iconSize: [28, 32], iconAnchor: [14, 28], popupAnchor: [0, -22] });
  // Merge nearby pins into numbered clusters on the full map; the single-profile map keeps plain markers.
  if (!profileOnly && typeof L.markerClusterGroup === "function") {
    // The cluster layer reads the map's zoom when it is added, so give the map a starting view first.
    map.setView([40.73, -73.97], 11);
    clusterLayer = L.markerClusterGroup({
      showCoverageOnHover: false,
      maxClusterRadius: 45,
      chunkedLoading: true,
      iconCreateFunction(cluster) {
        const count = cluster.getChildCount();
        const tier = count < 10 ? "sm" : count < 100 ? "md" : "lg";
        const size = { sm: 34, md: 42, lg: 50 }[tier];
        return L.divIcon({
          className: `hotspot-cluster hotspot-cluster-${tier}`,
          html: `<span role="img" aria-label="${count} hotspots">${count}</span>`,
          iconSize: [size, size],
        });
      },
    }).addTo(map);
  }
  const markerLayer = clusterLayer || map;
  const groups = new Map();
  for (const hotspot of hotspots) {
    const latitude = Number(hotspot.latitude);
    const longitude = Number(hotspot.longitude);
    if (hotspot.latitude == null || hotspot.longitude == null || !Number.isFinite(latitude) || !Number.isFinite(longitude) || Math.abs(latitude) > 90 || Math.abs(longitude) > 180) continue;
    const key = `${latitude},${longitude}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(hotspot);
  }

  for (const group of groups.values()) {
    const first = group[0];
    const title = group.length > 1 ? `${first.name}: ${group.length} hotspots at this location` : first.name;
    const marker = L.marker([Number(first.latitude), Number(first.longitude)], { icon, title, alt: title, keyboard: true, riseOnHover: true });
    // Markers leave and re-enter the page as clusters open and close, so reapply the selected style.
    marker.on("add", () => {
      if (selectedMarker === marker) marker.getElement()?.classList.add("is-selected");
    });
    markerLayer.addLayer(marker);
    const popup = document.createElement("div");
    popup.className = "hotspot-popup";
    const popupTitle = document.createElement("div");
    popupTitle.className = "hotspot-popup-title";
    popupTitle.textContent = group.length > 1 ? "Hotspots at this location" : first.name;
    popup.append(popupTitle);

    if (group.length > 1 && !profileOnly) {
      for (const hotspot of group) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "popup-hotspot-choice";
        button.textContent = hotspot.choice_label;
        const description = document.createElement("small");
        description.textContent = [hotspot.provider, hotspot.ssid].filter(Boolean).join(" · ");
        button.append(description);
        button.addEventListener("click", () => selectHotspot(hotspot));
        popup.append(button);
      }
    } else {
      const location = document.createElement("p");
      location.className = "hotspot-popup-location";
      location.textContent = first.location || first.borough;
      popup.append(location);
      if (!profileOnly) {
        const link = document.createElement("a");
        link.href = first.profile_url;
        link.textContent = "View hotspot profile";
        popup.append(link);
      }
    }
    marker.bindPopup(popup, { maxWidth: 260 });
    marker.on("click", () => selectHotspot(first));
    for (const hotspot of group) markers.set(String(hotspot.id), marker);
  }

  const uniqueMarkers = [...new Set(markers.values())];
  let searchCircle;
  if (!profileOnly && searchOrigin) {
    const latitude = Number(searchOrigin.latitude);
    const longitude = Number(searchOrigin.longitude);
    const radius = Number(searchOrigin.radius_m);
    if (Number.isFinite(latitude) && Number.isFinite(longitude) && Number.isFinite(radius) && Math.abs(latitude) <= 90 && Math.abs(longitude) <= 180 && radius > 0 && radius <= 10000) {
      const point = [latitude, longitude];
      const centerIcon = L.divIcon({ className: "search-origin-icon", html: '<span class="search-origin-pin"></span>', iconSize: [20, 20], iconAnchor: [10, 10] });
      const label = document.createElement("strong");
      label.textContent = `Search center: ${searchOrigin.label || searchOrigin.name}`;
      L.marker(point, { icon: centerIcon, title: label.textContent, alt: label.textContent, zIndexOffset: 1000 }).bindPopup(label).addTo(map);
      searchCircle = L.circle(point, { radius, color: "#075adb", weight: 1.5, fillOpacity: 0.06, interactive: false }).addTo(map);
    }
  }
  // "Near me": show the visitor's location and frame it with the closest hotspots.
  const near = (mapElement.dataset.near || "").split(",").map(Number);
  const hasNear = !profileOnly && near.length === 2 && near.every(Number.isFinite);
  if (hasNear) {
    const youIcon = L.divIcon({ className: "you-are-here-icon", html: '<span class="you-are-here"></span>', iconSize: [18, 18], iconAnchor: [9, 9] });
    L.marker(near, { icon: youIcon, title: "Your location", alt: "Your location", keyboard: false, zIndexOffset: 1000 })
      .bindPopup("Your location")
      .addTo(map);
  }
  const nearestPoints = hasNear
    ? hotspots
        .filter((hotspot) => typeof hotspot.distance_miles === "number")
        .sort((a, b) => a.distance_miles - b.distance_miles)
        .slice(0, 5)
        .map((hotspot) => [Number(hotspot.latitude), Number(hotspot.longitude)])
    : [];
  if (searchCircle) {
    map.fitBounds(searchCircle.getBounds(), { padding: [30, 30], maxZoom: 16 });
  } else if (hasNear && nearestPoints.length) {
    map.fitBounds(L.latLngBounds([near, ...nearestPoints]), { padding: [45, 45], maxZoom: 16 });
  } else if (uniqueMarkers.length === 1) {
    map.setView(uniqueMarkers[0].getLatLng(), 15);
  } else if (uniqueMarkers.length > 1) {
    map.fitBounds(L.featureGroup(uniqueMarkers).getBounds(), { padding: [35, 35], maxZoom: 14 });
  } else {
    map.setView([40.73, -73.97], 11);
    showNotice("These records have no map coordinates. Browse the profiles to view their location information.");
  }
  if (hotspots[0]) selectHotspot(hotspots[0]);
})();
