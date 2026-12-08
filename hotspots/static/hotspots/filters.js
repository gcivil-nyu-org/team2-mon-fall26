(() => {
  "use strict";

  // Without JavaScript the Search button applies the filters. With it, picking
  // a dropdown value applies that filter straight away.
  const form = document.getElementById("hotspot-filters");
  if (!form) return;
  document.documentElement.classList.add("js");
  // Leave blank fields out of the URL so links stay short and shareable.
  form.addEventListener("formdata", (event) => {
    for (const [name, value] of [...event.formData.entries()]) {
      if (!String(value).trim()) event.formData.delete(name);
    }
  });
  const nearInput = document.getElementById("filter-near");
  const sortSelect = document.getElementById("filter-sort");
  const nearButton = document.querySelector("[data-near-me]");
  const nearStatus = document.getElementById("near-me-status");
  const queryInput = document.getElementById("search-q");
  const candidateInput = document.getElementById("filter-location-id");
  const radius = document.getElementById("filter-radius");
  const modeControls = [...form.querySelectorAll('[name="mode"]')];

  function nearbyMode() {
    return form.querySelector('[name="mode"]:checked')?.value === "nearby";
  }

  function updateMode() {
    const nearby = nearbyMode();
    form.dataset.searchMode = nearby ? "nearby" : "keyword";
    if (radius) radius.disabled = !nearby;
    const radiusField = document.getElementById("search-radius-field");
    if (radiusField) radiusField.hidden = !nearby;
    document.getElementById("search-q-label").textContent = nearby ? "Landmark or full street address" : "Hotspot name, provider, or recorded address";
    document.getElementById("search-mode-help").textContent = nearby ? "Find hotspots around a landmark or a full street address. A place is looked up only when you search." : "Match hotspot names, providers, and recorded addresses.";
    queryInput.placeholder = nearby ? "e.g. Bryant Park or 476 Fifth Avenue" : "e.g. City Tech, Court St or 11201";
    if (sortSelect) {
      const namedPlace = nearby && queryInput.value.trim();
      sortSelect.querySelector('option[value=""]').textContent = namedPlace ? "Nearest first" : "Default order";
      sortSelect.querySelector('option[value="nearest"]').textContent = namedPlace ? "Nearest to this place" : "Nearest to me";
    }
    if (nearby && nearInput) nearInput.value = "";
  }
  modeControls.forEach((radio) => radio.addEventListener("change", () => {
    if (candidateInput) candidateInput.value = "";
    updateMode();
  }));
  queryInput?.addEventListener("input", () => {
    if (candidateInput) candidateInput.value = "";
    updateMode();
  });
  form.addEventListener("submit", () => {
    if (nearbyMode() && queryInput?.value.trim()) {
      document.getElementById("place-search-loading").hidden = false;
      document.getElementById("hotspot-search-submit").setAttribute("aria-busy", "true");
    }
  });
  window.addEventListener("pageshow", () => {
    const loading = document.getElementById("place-search-loading");
    if (loading) loading.hidden = true;
    document.getElementById("hotspot-search-submit")?.removeAttribute("aria-busy");
  });

  function showNearStatus(message) {
    if (!nearStatus) return;
    nearStatus.textContent = message;
    nearStatus.hidden = false;
  }

  // "Near me": ask the browser for the visitor's location, then reload the results
  // sorted by distance. The results URL includes the rounded coordinates.
  function locate() {
    if (!navigator.geolocation || !window.isSecureContext) {
      showNearStatus("Your browser can't share your location on this page. Search by neighborhood or ZIP code instead.");
      return;
    }
    if (nearButton) nearButton.setAttribute("aria-busy", "true");
    showNearStatus("Finding your location… The results URL will include your rounded coordinates.");
    navigator.geolocation.getCurrentPosition(
      (position) => {
        // Near me keeps its original distance-sort behavior, independent of
        // a named-place radius search or its previously selected candidate.
        if (nearbyMode()) {
          const keyword = form.querySelector('[name="mode"][value="keyword"]');
          if (keyword) keyword.checked = true;
          queryInput.value = "";
          if (candidateInput) candidateInput.value = "";
          updateMode();
        }
        nearInput.value = `${position.coords.latitude.toFixed(4)},${position.coords.longitude.toFixed(4)}`;
        if (sortSelect) sortSelect.value = "nearest";
        form.requestSubmit();
      },
      (error) => {
        if (nearButton) nearButton.removeAttribute("aria-busy");
        if (sortSelect && sortSelect.value === "nearest" && !nearInput.value) sortSelect.value = "";
        showNearStatus(
          error.code === error.PERMISSION_DENIED
            ? "Location access is blocked. Allow it for this site in your browser, or search by neighborhood or ZIP code instead."
            : "We couldn't find your location. Try again, or search by neighborhood or ZIP code instead.",
        );
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 },
    );
  }

  if (nearButton && nearInput) nearButton.addEventListener("click", locate);
  for (const select of form.querySelectorAll("select[data-autosubmit]")) {
    select.addEventListener("change", () => {
      // Sorting by distance needs a location first.
      if (select === sortSelect && select.value === "nearest" && nearInput && !nearInput.value && !(nearbyMode() && queryInput?.value.trim())) {
        locate();
        return;
      }
      form.requestSubmit();
    });
  }
})();
