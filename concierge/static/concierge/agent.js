(() => {
  "use strict";

  const app = document.getElementById("agent-app");
  if (!app) return;
  const config = JSON.parse(document.getElementById("agent-config").textContent);
  const get = (id) => document.getElementById(`agent-${id}`);
  const feed = get("feed");
  const input = get("input");
  const messages = get("messages");
  const status = get("status");
  const results = get("results");
  const groups = get("result-groups");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const markers = new Map();
  const cards = new Map();
  let map;
  let mapLayer;
  let bounds = [];
  let selectedId;
  let mapMovedByUser = false;
  let history = [];
  let lastRequest;
  let pendingChoice;
  let previousSearch;
  let active;
  let generation = 0;
  let compositionEnded = -Infinity;
  let composing = false;
  let follow = true;
  let userScrollDirection = 0;
  let pointerScrolling = false;
  let previousTop = 0;
  let touchY = null;
  let expectedTop = null;
  let healthVersion = 0;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function safeLink(label, href, external = true) {
    if (typeof href !== "string" || !href.trim()) return null;
    try {
      const url = new URL(href, window.location.origin);
      if (!["http:", "https:"].includes(url.protocol)) return null;
      if (!external && url.origin !== window.location.origin) return null;
      const link = element("a", "", label);
      link.href = url.href;
      if (external) {
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.setAttribute("aria-label", `${label} (opens in a new tab)`);
      }
      return link;
    } catch {
      return null;
    }
  }

  function distanceFromBottom() {
    return Math.max(0, feed.scrollHeight - feed.clientHeight - feed.scrollTop);
  }

  function updateJump() {
    get("jump").hidden = distanceFromBottom() <= 120;
  }

  function scrollToLatest() {
    expectedTop = Math.max(0, feed.scrollHeight - feed.clientHeight);
    feed.scrollTop = expectedTop;
    previousTop = feed.scrollTop;
    updateJump();
  }

  // Decide before adding content: a large new block must not revoke follow mode.
  function appendToFeed(change) {
    const shouldFollow = follow && distanceFromBottom() <= 40;
    change();
    if (shouldFollow) scrollToLatest();
    else updateJump();
  }

  function pauseFollow() {
    follow = false;
    userScrollDirection = -1;
    expectedTop = null;
  }

  feed.addEventListener("wheel", (event) => {
    if (event.deltaY < 0) pauseFollow();
    else if (event.deltaY > 0) userScrollDirection = 1;
  }, { passive: true });
  feed.addEventListener("touchstart", (event) => { touchY = event.touches[0]?.clientY; }, { passive: true });
  feed.addEventListener("touchmove", (event) => {
    const next = event.touches[0]?.clientY;
    if (touchY != null && next != null) {
      if (next > touchY) pauseFollow();
      else if (next < touchY) userScrollDirection = 1;
    }
    touchY = next;
  }, { passive: true });
  feed.addEventListener("keydown", (event) => {
    if (["ArrowUp", "PageUp", "Home"].includes(event.key) || (event.key === " " && event.shiftKey)) pauseFollow();
    if (["ArrowDown", "PageDown", "End"].includes(event.key) || (event.key === " " && !event.shiftKey)) userScrollDirection = 1;
  });
  feed.addEventListener("pointerdown", () => { pointerScrolling = true; });
  window.addEventListener("pointerup", () => { pointerScrolling = false; });
  feed.addEventListener("scroll", () => {
    const top = feed.scrollTop;
    const isExpected = expectedTop != null && Math.abs(top - expectedTop) < 2;
    if (isExpected) expectedTop = null;
    else if (pointerScrolling) {
      if (top < previousTop) pauseFollow();
      else if (top > previousTop) userScrollDirection = 1;
    }
    if (!isExpected && userScrollDirection > 0 && top >= previousTop && distanceFromBottom() <= 40) {
      follow = true;
      userScrollDirection = 0;
    }
    previousTop = top;
    updateJump();
  }, { passive: true });
  get("jump").addEventListener("click", () => {
    follow = true;
    userScrollDirection = 0;
    scrollToLatest();
  });

  function setMode(mode) {
    get("mode").textContent = mode === "ai" ? "AI assistant" : mode === "search" ? "Search mode" : "Currently unavailable";
  }

  function setBusy(busy) {
    get("send").hidden = busy;
    get("stop").hidden = !busy;
    get("send").disabled = busy || !input.value.trim();
    get("retry").hidden = busy || !lastRequest;
    get("reset").disabled = !messages.children.length;
    get("form").setAttribute("aria-busy", busy ? "true" : "false");
  }

  function newMessage(role, text = "") {
    const article = element("article", `agent-message agent-message-${role}`);
    article.append(element("p", "agent-message-author", role === "user" ? "You" : "Connect NYC"));
    const body = element("div", "agent-message-text");
    const textNode = document.createTextNode(text);
    body.append(textNode);
    article.append(body);
    appendToFeed(() => messages.append(article));
    return { article, body, textNode };
  }

  function createTurn() {
    const message = newMessage("assistant");
    message.article.setAttribute("aria-busy", "true");
    const preamble = element("p", "agent-preamble");
    preamble.hidden = true;
    message.article.insertBefore(preamble, message.body);
    const record = element("details", "agent-work-record");
    record.hidden = true;
    const summary = element("summary", "", "Search activity");
    const list = element("ul", "agent-work-list");
    record.append(summary, list);
    message.article.insertBefore(record, message.body);
    const state = element("p", "agent-message-state", "Finding a starting point…");
    message.article.append(state);
    return { ...message, preamble, record, summary, list, state, tools: new Map(), buffer: "", text: "", frame: null, completed: false, failed: false, stopped: false, controller: new AbortController() };
  }

  function showChoices(turn, data) {
    if (!Array.isArray(data.choices) || !data.choices.length) return;
    flushText(turn);
    const group = element("div", "agent-choices");
    group.setAttribute("role", "group");
    group.setAttribute("aria-label", "Choose a search location");
    const choices = data.choices.slice(0, 5);
    const buttons = choices.map((choice, index) => {
      const button = element("button", "agent-choice");
      button.type = "button";
      button.disabled = true;
      button.append(element("span", "", String(index + 1)), element("span", "", choice.label));
      button.addEventListener("click", () => send(`Use ${choice.label}`, false, choice));
      group.append(button);
      return button;
    });
    turn.options = { query: data.query, choices, buttons };
    appendToFeed(() => turn.article.insertBefore(group, turn.state));
  }

  function repeatsLocation(message) {
    // A branch can carry the same name as the entire library system.
    // Repeating an ambiguous query does not identify that branch.
    const normalize = (value) => value.toLowerCase().replace(/[.!?]+$/, "").trim()
      .replace(/^the /, "").replace(/^nypl$/, "new york public library");
    return pendingChoice.choices.length > 1 && normalize(message) === normalize(pendingChoice.query);
  }

  function matchReply(message) {
    const { choices } = pendingChoice;
    const number = message.match(/^(?:option\s*|#)?([1-5])[.!]?$/i);
    if (number) return choices[Number(number[1]) - 1];
    const reply = message.toLowerCase().replace(/[.!]+$/, "").trim();
    const matches = choices.filter((item) => [item.name, item.label].some((text) => text.toLowerCase() === reply));
    if (matches.length === 1) return matches[0];
    if (/^(manhattan|brooklyn|queens|bronx|staten island)$/.test(reply)) {
      const local = choices.filter((item) => item.label.toLowerCase().split(", ").includes(reply));
      if (local.length === 1) return local[0];
    }
    if (choices.length !== 1 || !/^(?:yes|yep|yeah|correct|confirm|that's right)\b/.test(reply)) return;
    const rest = reply.replace(/^(?:yes|yep|yeah|correct|confirm|that's right)[,\s]*/, "");
    const name = choices[0].name.toLowerCase();
    if (!rest || rest === "please") return choices[0];
    const detail = rest.replace(/^the /, "");
    if (detail !== name && !detail.startsWith(name + " ") && !detail.startsWith(name + ",")) return;
    if (/\b(?:but|instead|not|actually)\b/.test(detail)) return;
    const borough = /\b(?:manhattan|brooklyn|queens|bronx|staten island)\b/.exec(detail)?.[0];
    if (!borough || choices[0].label.toLowerCase().includes(borough)) return choices[0];
  }

  function flushText(turn) {
    if (turn.frame != null) cancelAnimationFrame(turn.frame);
    turn.frame = null;
    if (!turn.buffer) return;
    const pending = turn.buffer;
    turn.buffer = "";
    turn.text += pending;
    appendToFeed(() => {
      // Append to the same text node so selections in earlier text survive.
      turn.textNode.appendData(pending);
      turn.state.hidden = true;
    });
  }

  function queueText(turn, text) {
    if (typeof text !== "string" || !text) return;
    turn.buffer += text;
    if (document.hidden || reducedMotion.matches) flushText(turn);
    else if (turn.frame == null) turn.frame = requestAnimationFrame(() => flushText(turn));
  }

  document.addEventListener("visibilitychange", () => {
    if (active) flushText(active);
  });

  function toolEvent(turn, data, done) {
    const key = String(data.id || data.name || "search");
    let entry = turn.tools.get(key);
    appendToFeed(() => {
      turn.record.hidden = false;
      if (!entry) {
        entry = element("li", "", "Searching places");
        turn.tools.set(key, entry);
        turn.list.append(entry);
      }
      const label = typeof data.label === "string" ? data.label : "Search places";
      const count = Number.isFinite(data.count) ? ` (${data.count} found)` : "";
      const failed = data.error || ["throttled", "unavailable", "invalid"].includes(data.status);
      entry.dataset.state = done ? failed ? "error" : "done" : "running";
      entry.textContent = done ? `${label}${failed ? " — unavailable" : data.status === "ambiguous" ? " — choose a location" : count}` : label;
      const running = [...turn.tools.values()].find((item) => item.dataset.state === "running");
      turn.summary.textContent = running ? `${running.textContent}…` : `Search activity (${turn.tools.size})`;
    });
    // Native details stays in the state the reader chose, including after completion.
  }

  function coordinates(item) {
    if (item?.latitude == null || item?.longitude == null) return null;
    const latitude = Number(item.latitude);
    const longitude = Number(item.longitude);
    if (!Number.isFinite(latitude) || !Number.isFinite(longitude) || Math.abs(latitude) > 90 || Math.abs(longitude) > 180) return null;
    return [latitude, longitude];
  }

  function showMapNotice(message) {
    get("map-notice").textContent = message;
    get("map-notice").hidden = false;
  }

  function prepareMap() {
    if (!window.L) {
      showMapNotice("The map could not load. You can still browse your place results below.");
      return;
    }
    map = L.map(get("map"), { scrollWheelZoom: false }).setView([40.746, -73.982], 12);
    map.zoomControl.setPosition("topright");
    mapLayer = L.layerGroup().addTo(map);
    map.on("dragstart", () => { mapMovedByUser = true; });
    get("map").addEventListener("wheel", () => { mapMovedByUser = true; }, { passive: true });
    get("map").addEventListener("keydown", () => { mapMovedByUser = true; });
    get("map").addEventListener("click", (event) => {
      if (event.target.closest(".leaflet-control-zoom")) mapMovedByUser = true;
    });
    if (config.mapTileUrl) {
      L.tileLayer(config.mapTileUrl, { maxZoom: 19, attribution: config.mapAttribution || "" })
        .on("tileerror", () => showMapNotice("Some map tiles could not load. Place details and links are still available below."))
        .addTo(map);
    } else showMapNotice("Map tiles are unavailable. Place details and links are still available below.");
    if (window.ResizeObserver) new ResizeObserver(() => map.invalidateSize({ pan: false })).observe(get("map"));
  }

  function fitMap() {
    if (!map || !bounds.length) return;
    map.fitBounds(bounds, { padding: [38, 38], maxZoom: 16, animate: false });
  }
  get("map-fit").addEventListener("click", fitMap);

  function selectResult(key, fromMap) {
    if (selectedId) {
      cards.get(selectedId)?.classList.remove("is-selected");
      cards.get(selectedId)?.querySelector("button")?.setAttribute("aria-pressed", "false");
      markers.get(selectedId)?.getElement()?.classList.remove("is-selected");
    }
    selectedId = key;
    const card = cards.get(key);
    const marker = markers.get(key);
    card?.classList.add("is-selected");
    card?.querySelector("button")?.setAttribute("aria-pressed", "true");
    marker?.getElement()?.classList.add("is-selected");
    if (fromMap && card) {
      const offset = card.getBoundingClientRect().top - results.getBoundingClientRect().top;
      results.scrollTop += offset - 10;
    } else if (marker) {
      mapMovedByUser = true;
      map.panTo(marker.getLatLng(), { animate: !reducedMotion.matches });
      marker.openPopup();
    }
  }

  function distanceLabel(item, kind) {
    if (kind === "hotspot" && item.distance_miles != null && Number.isFinite(Number(item.distance_miles))) return `${Number(item.distance_miles).toFixed(1)} mi`;
    if (item.distance_m == null || !Number.isFinite(Number(item.distance_m))) return "";
    const distance = Number(item.distance_m);
    return distance < 1000 ? `${Math.round(distance)} m` : `${(distance / 1000).toFixed(1)} km`;
  }

  function sourceLabel(item, kind, source) {
    const snapshot = typeof source === "object" && source ? source : {};
    const sourceName = typeof item.source === "string" ? item.source : kind === "hotspot" ? "NYC Open Data" : snapshot.name || "OpenStreetMap";
    const date = item.source_acquired_on || item.source_acquired_at || item.source_date || item.source_updated_at || item.snapshot_date || (kind === "place" ? snapshot.acquired_at || snapshot.snapshot_date || snapshot.date : null);
    return `${sourceName}${date ? ` · Acquired ${String(date).slice(0, 10)}` : ""}`;
  }

  function resultCard(item, kind, index, source) {
    const key = `${kind}:${item.id ?? index}`;
    const name = typeof item.name === "string" && item.name.trim() ? item.name : kind === "hotspot" ? "Unnamed Wi-Fi hotspot" : "Unnamed place";
    const point = coordinates(item);
    const card = element("li", `agent-result-card${kind === "place" ? " is-place" : ""}`);
    const top = element("div", "agent-result-top");
    top.append(element("span", "agent-result-kind", kind === "hotspot" ? "W" : "◆"));
    const main = element("div", "agent-result-main");
    const select = element("button", "agent-result-select", name);
    select.type = "button";
    select.setAttribute("aria-pressed", "false");
    select.setAttribute("aria-label", `${name}, ${kind === "hotspot" ? "Wi-Fi hotspot" : "nearby place"}, select on map`);
    select.addEventListener("click", () => selectResult(key, false));
    main.append(select);
    const category = kind === "hotspot" ? "Wi-Fi hotspot" : item.category_label || "Nearby place";
    const description = kind === "hotspot" ? item.provider : item.address;
    main.append(element("p", "agent-result-subtitle", `${category}${description ? ` · ${description}` : ""}`));
    top.append(main);
    const distance = distanceLabel(item, kind);
    if (distance) top.append(element("span", "agent-result-distance", distance));
    card.append(top);
    if (kind === "place" && item.hotspot_name) card.append(element("p", "agent-result-subtitle", `Near ${item.hotspot_name}`));
    if (kind === "hotspot") {
      const rating = item.average_rating == null ? null : Number(item.average_rating);
      const count = Number(item.rating_count) || 0;
      const ratingNode = element("p", "agent-result-rating", Number.isFinite(rating) && count > 0 ? `★ ${rating.toFixed(1)} ` : "No community ratings yet");
      if (Number.isFinite(rating) && count > 0) ratingNode.append(element("span", "", `from ${count} ${count === 1 ? "rating" : "ratings"}`));
      card.append(ratingNode);
      if (item.has_demo_reviews) card.append(element("p", "agent-result-note", "Includes fictional demo ratings."));
    }
    card.append(element("p", "agent-result-source", sourceLabel(item, kind, source)));
    const links = element("div", "agent-result-links");
    const choices = kind === "hotspot" ? [safeLink("View hotspot", item.profile_url, false), safeLink("Source", item.source_url)] : [safeLink("Website", item.website), safeLink("OpenStreetMap", item.osm_url)];
    if (point) choices.push(safeLink("Directions", `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(point.join(","))}`));
    choices.filter(Boolean).forEach((link) => links.append(link));
    if (links.childElementCount) card.append(links);
    cards.set(key, card);
    if (point && mapLayer) {
      bounds.push(point);
      const icon = L.divIcon({ className: `agent-map-marker${kind === "place" ? " is-place" : ""}`, html: `<span>${kind === "hotspot" ? "W" : "◆"}</span>`, iconSize: [28, 28], iconAnchor: [14, 14] });
      const popup = element("div", "agent-popup");
      popup.append(element("strong", "", name), element("span", "", category));
      const marker = L.marker(point, { icon, title: name, alt: `${category}: ${name}`, zIndexOffset: kind === "hotspot" ? 100 : 0 }).bindPopup(popup).addTo(mapLayer);
      marker.on("click", () => selectResult(key, true));
      markers.set(key, marker);
    }
    return card;
  }

  function renderMap(data) {
    const hotspots = Array.isArray(data.hotspots) ? data.hotspots.filter((item) => item && typeof item === "object") : [];
    const places = Array.isArray(data.places) ? data.places.filter((item) => item && typeof item === "object") : [];
    const lastSelected = selectedId;
    mapLayer?.clearLayers();
    markers.clear();
    cards.clear();
    bounds = [];
    groups.replaceChildren();
    const count = hotspots.length + places.length;
    get("map-invitation").hidden = true;
    get("results-empty").hidden = count > 0;
    if (!count) {
      get("results-empty").querySelector("p").textContent = "No places matched this search.";
      get("results-empty").querySelector("span").textContent = "Try a nearby neighborhood, another type of place, or a larger radius.";
    }
    for (const [kind, items, label] of [["hotspot", hotspots, "Wi-Fi hotspots"], ["place", places, "Nearby places"]]) {
      if (!items.length) continue;
      const section = element("section", "agent-result-group");
      const heading = element("h3", "", label);
      heading.append(element("span", "", `${items.length} ${items.length === 1 ? "result" : "results"}`));
      section.append(heading);
      const list = element("ul", "agent-result-list");
      items.forEach((item, index) => list.append(resultCard(item, kind, index, data.source)));
      section.append(list);
      if (kind === "place") section.append(element("p", "agent-result-note", "Distances are from the hotspot named on each card, not a walking route."));
      groups.append(section);
    }
    const origin = coordinates(data.origin);
    if (origin) bounds.push(origin);
    const radius = Number(data.radius_m);
    const radiusText = Number.isFinite(radius) && radius > 0 ? ` · within ${radius < 1000 ? `${radius} m` : `${radius / 1000} km`}` : "";
    get("map-caption").textContent = `${hotspots.length} Wi-Fi ${hotspots.length === 1 ? "hotspot" : "hotspots"} · ${places.length} nearby ${places.length === 1 ? "place" : "places"}${radiusText}`;
    get("map-fit").hidden = !map || !bounds.length;
    if (lastSelected && cards.has(lastSelected)) {
      selectedId = lastSelected;
      cards.get(lastSelected).classList.add("is-selected");
      cards.get(lastSelected).querySelector("button").setAttribute("aria-pressed", "true");
      markers.get(lastSelected)?.getElement()?.classList.add("is-selected");
    } else selectedId = null;
    if (!mapMovedByUser) {
      fitMap();
    }
  }

  function handleEvent(turn, name, data) {
    if (turn.completed || turn.failed) return;
    if (name === "status") {
      if (data.mode) setMode(data.mode);
      if (typeof data.message === "string") {
        status.textContent = data.message;
        if (!turn.text && !turn.buffer) turn.state.textContent = data.message;
      }
    } else if (name === "preamble" && typeof data.text === "string") {
      appendToFeed(() => {
        turn.preamble.textContent = data.text;
        turn.preamble.hidden = false;
        turn.state.hidden = true;
      });
    } else if (name === "tool_start" || name === "tool_progress") toolEvent(turn, data, false);
    else if (name === "tool_end") toolEvent(turn, data, true);
    else if (name === "location_choices") showChoices(turn, data);
    else if (name === "answer_reset") {
      if (turn.frame != null) cancelAnimationFrame(turn.frame);
      turn.frame = null;
      turn.text = turn.buffer = "";
      appendToFeed(() => { turn.textNode.data = ""; });
    }
    else if (name === "map_update") {
      turn.receivedMap = true;
      renderMap(data);
    }
    else if (name === "text_delta") queueText(turn, data.text);
    else if (name === "error") {
      flushText(turn);
      turn.failed = true;
      turn.state.textContent = data.message || "The search was interrupted. Try again.";
      turn.state.classList.add("is-error");
      turn.state.hidden = false;
      status.textContent = turn.state.textContent;
      turn.retryable = data.retryable !== false;
    } else if (name === "done") {
      flushText(turn);
      turn.completed = true;
      turn.retryable = data.retryable === true;
      if (data.search || turn.receivedMap || turn.options) previousSearch = data.search;
      if (!turn.receivedMap && groups.children.length) get("map-caption").textContent = "Previous search results · no new places for this message";
      if (data.mode) setMode(data.mode);
      if (!turn.text) {
        turn.state.hidden = false;
        turn.state.textContent = "Search complete. Explore the places on the map.";
      }
      status.textContent = turn.retryable ? "Try again in a moment." : data.mode === "search" ? "Search complete. Search mode uses the available place records." : "Ready for your next idea.";
    }
  }

  // SSE frames may be split anywhere, including between CR and LF or UTF-8 bytes.
  async function readEvents(response, turn, requestGeneration) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    function consume(final) {
      let match;
      while ((match = /\r?\n\r?\n/.exec(buffer))) {
        const frame = buffer.slice(0, match.index);
        buffer = buffer.slice(match.index + match[0].length);
        dispatch(frame);
      }
      if (final && buffer.trim()) dispatch(buffer);
    }
    function dispatch(frame) {
      if (requestGeneration !== generation) return;
      let name = "message";
      const data = [];
      for (const line of frame.split(/\r?\n/)) {
        if (line.startsWith("event:")) name = line.slice(6).trim();
        else if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, ""));
      }
      if (!data.length) return;
      const parsed = JSON.parse(data.join("\n"));
      handleEvent(turn, name, parsed);
    }
    try {
      while (true) {
        const { value, done } = await reader.read();
        buffer += decoder.decode(value, { stream: !done });
        consume(done);
        if (done || turn.completed || turn.failed) break;
      }
    } finally {
      await reader.cancel().catch(() => {});
      reader.releaseLock();
    }
  }

  function csrfToken() {
    const inputToken = app.querySelector('[name="csrfmiddlewaretoken"]')?.value;
    if (inputToken) return inputToken;
    const cookie = document.cookie.split(";").find((part) => part.trim().startsWith("csrftoken="));
    return cookie ? decodeURIComponent(cookie.trim().slice(10)) : "";
  }

  async function send(message, retry = false, selection) {
    message = message.trim().slice(0, 2000);
    if (!message || active) return;
    let choice;
    if (pendingChoice) {
      const repeated = !selection && !retry && repeatsLocation(message);
      const selected = selection || (!retry && !repeated && matchReply(message));
      if (selected) choice = { query: pendingChoice.query, candidate_id: selected.candidate_id };
      else if (repeated || (!retry && /^(?:yes|yep|yeah|correct|confirm|#?\d+)[.!]?$/i.test(message))) {
        status.textContent = "Please choose a location above or reply with its number.";
        pendingChoice.buttons[0].focus();
        return;
      }
      for (const button of pendingChoice.buttons) button.disabled = true;
      pendingChoice = null;
    }
    const prior = retry && lastRequest ? lastRequest.history : history.slice(-12);
    const context = retry ? lastRequest.context : choice ? { location_choice: choice } : {
      ...(config.hotspotId ? { hotspot_id: config.hotspotId } : {}),
      ...(previousSearch ? { previous_search: previousSearch } : {}),
    };
    lastRequest = { message, context, history: prior.map((item) => ({ role: item.role, content: item.content.slice(0, 2000) })) };
    const payload = { message, history: lastRequest.history, context };
    while (payload.history.length && new TextEncoder().encode(JSON.stringify(payload)).length > 20000) payload.history.shift();
    if (!payload.history.some((item) => item.role === "user")) delete context.previous_search;
    history = [...lastRequest.history, { role: "user", content: message }];
    input.value = "";
    input.style.height = "auto";
    follow = true;
    userScrollDirection = 0;
    get("welcome").hidden = true;
    scrollToLatest();
    newMessage("user", message);
    const turn = createTurn();
    active = turn;
    healthVersion += 1;
    const requestGeneration = ++generation;
    mapMovedByUser = false;
    status.textContent = "Finding a starting point…";
    if (groups.children.length) get("map-caption").textContent = "Previous search results · updating…";
    setBusy(true);
    scrollToLatest();
    try {
      const response = await fetch(config.chatUrl, {
        method: "POST",
        credentials: "same-origin",
        signal: turn.controller.signal,
        headers: { "Content-Type": "application/json", "Accept": "text/event-stream", "X-CSRFToken": csrfToken() },
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        turn.retryable = error.retryable !== false;
        throw new Error(error.error || (response.status === 403 ? "Your session needs a refresh. Reload this page and try again." : "The planner is unavailable. Try again in a moment."));
      }
      if (!response.body || !response.headers.get("content-type")?.includes("text/event-stream")) throw new Error("The planner returned an unexpected response. Try again.");
      await readEvents(response, turn, requestGeneration);
      if (!turn.completed && !turn.failed && !turn.stopped) throw new Error("The connection ended before the answer was complete. Try again.");
    } catch (error) {
      if (requestGeneration !== generation) return;
      flushText(turn);
      turn.state.hidden = false;
      if (turn.stopped || error.name === "AbortError") {
        turn.stopped = true;
        turn.state.textContent = "Stopped. Your results and any answer received are kept.";
        status.textContent = "Stopped. You can retry or ask something else.";
      } else {
        turn.failed = true;
        turn.state.classList.add("is-error");
        turn.state.textContent = error.message || "The search could not finish. Try again.";
        status.textContent = turn.state.textContent;
      }
    } finally {
      if (requestGeneration === generation) {
        flushText(turn);
        for (const entry of turn.tools.values()) {
          if (entry.dataset.state === "running") {
            entry.dataset.state = "stopped";
            entry.textContent += turn.stopped ? " — stopped" : " — incomplete";
          }
        }
        if (turn.tools.size) turn.summary.textContent = `Search activity (${turn.tools.size})`;
        if (turn.completed && turn.text) history.push({ role: "assistant", content: turn.text.slice(0, 2000) });
        history = history.slice(-12);
        active = null;
        turn.article.setAttribute("aria-busy", "false");
        if (turn.completed && turn.options) {
          pendingChoice = turn.options;
          for (const button of pendingChoice.buttons) button.disabled = false;
          status.textContent = "Choose a place to continue, or try a different location.";
        }
        if (!turn.receivedMap && !turn.completed && groups.children.length) get("map-caption").textContent = "Previous search results · kept for reference";
        setBusy(false);
        get("retry").hidden = turn.completed ? !turn.retryable : turn.retryable === false;
        updateJump();
      }
    }
  }

  get("form").addEventListener("submit", (event) => {
    event.preventDefault();
    send(input.value);
  });
  input.addEventListener("compositionstart", () => { composing = true; });
  input.addEventListener("compositionend", () => { composing = false; compositionEnded = performance.now(); });
  input.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.shiftKey) return;
    if (event.isComposing || composing || event.keyCode === 229 || performance.now() - compositionEnded < 500) return;
    event.preventDefault();
    if (!active) send(input.value);
  });
  input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = `${Math.min(132, input.scrollHeight)}px`;
    get("send").disabled = Boolean(active) || !input.value.trim();
  });
  app.querySelectorAll("[data-prompt]").forEach((button) => button.addEventListener("click", () => send(button.dataset.prompt)));
  get("stop").addEventListener("click", () => {
    if (!active) return;
    active.stopped = true;
    flushText(active);
    active.controller.abort();
  });
  get("retry").addEventListener("click", () => { if (lastRequest) send(lastRequest.message, true); });
  get("reset").addEventListener("click", () => {
    generation += 1;
    if (active) {
      active.controller.abort();
      if (active.frame != null) cancelAnimationFrame(active.frame);
    }
    active = null;
    history = [];
    lastRequest = null;
    pendingChoice = null;
    previousSearch = null;
    messages.replaceChildren();
    get("welcome").hidden = false;
    input.value = "";
    input.style.height = "auto";
    follow = true;
    userScrollDirection = 0;
    mapLayer?.clearLayers();
    markers.clear();
    cards.clear();
    bounds = [];
    selectedId = null;
    groups.replaceChildren();
    get("results-empty").hidden = false;
    get("results-empty").querySelector("p").textContent = "From a hotspot to your next stop.";
    get("results-empty").querySelector("span").textContent = "Find a connection, then see what’s around it.";
    get("map-invitation").hidden = false;
    get("map-caption").textContent = "New York City, ready to explore";
    get("map-fit").hidden = true;
    map?.setView([40.746, -73.982], 12, { animate: false });
    mapMovedByUser = false;
    status.textContent = "Choose a suggestion or make your own plan.";
    setBusy(false);
    get("jump").hidden = true;
    feed.scrollTop = 0;
    input.focus({ preventScroll: true });
  });

  async function checkAvailability() {
    const version = healthVersion;
    try {
      const response = await fetch(config.statusUrl, { credentials: "same-origin", headers: { "Accept": "application/json" } });
      const data = await response.json();
      if (version !== healthVersion) return;
      if (!response.ok || data.available === false || data.mode === "unavailable") throw new Error("unavailable");
      setMode(data.mode || (data.configured ? "ai" : "search"));
      if (data.mode === "search" || data.configured === false) status.textContent = "Search mode is ready. Find hotspots and nearby places using our records.";
    } catch {
      if (version !== healthVersion) return;
      setMode("unavailable");
      status.textContent = "The planner is unavailable. You can try a search again or explore the map.";
      const link = safeLink("Explore map", "/", false);
      if (link) {
        status.append(document.createTextNode(" "), link);
      }
    }
  }

  get("context").hidden = !config.hotspotId;
  prepareMap();
  checkAvailability();
})();
