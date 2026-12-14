// The model and Search mode share one interpretation of user-supplied limits.
const distance = /(?<![\w.])(\d+(?:\.\d+)?|\.\d+)\s*[-‐‑–—]?\s*(km|kilometers?|kilometres?|m|meters?|metres?|miles?|mi|feet|ft)\b/i;
const venuePatterns = [
  [/\bbook\s?stores?\b/i, 'bookstores'], [/\blibrar(?:y|ies)\b/i, 'libraries'],
  [/\b(caf[eé]s?|coffee)\b/i, 'cafes'], [/\b(art|arts|galler(?:y|ies)|museums?|exhibitions?)\b/i, 'arts'],
];
const streetEnd = /\b(?:broadway|avenue|ave|street|st|road|rd|boulevard|blvd|drive|dr|place|pl|lane|ln|parkway|pkwy)\.?$/i;

function intersection(value) {
  const roads = value.split(/\s+(?:and|&|at)\s+/i);
  return roads.length === 2 && roads.every(road => streetEnd.test(road.split(/,|\s+in\s+/i)[0].trim()));
}

function extractLocation(text) {
  const cleaned = text.replace(/\b(?:the\s+)?(?:corner|intersection)\s+of\s+/ig, 'near ')
    .replace(/\b(at|near|around|in)\s+near\s+/ig, 'near ')
    .replace(/\b(ave|st|rd|blvd)\.(?=\s)/ig, '$1');
  // In a standalone crossing, “at” joins street names and “in” qualifies
  // the borough. Neither preposition starts a new location.
  const bare = cleaned.split(/\s+(?:with|within|that|where|offering)\b|[?!]|\.(?:\s|$)/i, 1)[0].trim();
  if (!/^(?:at|in)\b|\b(?:find|show|near|around|wi-?fi|hotspots?)\b/i.test(bare) && intersection(bare)) return bare;
  const phrase = cleaned.match(/\b(?:near|around|in|at)\s+(.+?)(?=\s+(?:with|within|that|where|offering)\b|[?!]|\.(?:\s|$)|$)/i)?.[1]?.trim();
  if (phrase) {
    const [first, second] = phrase.split(/\s+and\s+/i);
    const pair = second && `${first} and ${second}`;
    if (pair && intersection(pair)) return pair;
    if (/^(?:this|the selected|my|me|here|there|this hotspot|the hotspot|that area|the same area|the same place)$/i.test(first)) return '';
    return first.replace(/,\s*$/, '');
  }
  // Replies are instructions about the last search, never place names.
  if (/^(?:(?:option\s*|#)?\d{1,2}|yes|yep|yeah|no|thanks|thank you|correct|confirm|that's right)[.!]?$/i.test(text)
    || /^(?:expand|widen|increase|decrease|reduce|extend|narrow|shrink|change|try|only|use|yes|no)\b/i.test(text)
    || /\b(?:find|show|compare|recommend|wifi|wi-fi|hotspots?|nearby|within|radius|there|here)\b/i.test(text)
    || /^(?:what about |how about )?(?:a |some )?(?:caf[eé]s?|coffee|libraries|library|bookstores?|arts?|(?:art )?galleries|museums?)\s*[?.!]?$/i.test(text.trim())) return '';
  return text.replace(/^what about\s+/i, '').replace(/[?.!]+$/, '').trim();
}

export function parseSearch(message) {
  const text = message.trim().replace(/\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b/g, value => value.replaceAll(',', ''));
  const match = text.match(distance);
  const unit = match?.[2].toLowerCase();
  const factor = unit?.startsWith('k') ? 1000 : /^mi/.test(unit) ? 1609.344 : /^(feet|ft)$/.test(unit) ? 0.3048 : 1;
  const requestedRadius = match ? Number(match[1]) * factor : undefined;
  const searchText = match ? text.replace(match[0], '')
    .replace(/\b(?:within|in)\s+(?:an?\s+)?(?:radius\s+)?(?:of|around)\b/i, 'near')
    .replace(/\bradius\s+of\b/i, 'near') : text;
  let location = extractLocation(searchText);
  // A venue in the origin, such as a library in a cafe search, is not a
  // separate preference. A numbered address takes precedence over its name.
  const preferences = location ? searchText.replace(location, '') : searchText;
  const categories = venuePatterns.filter(([pattern]) => pattern.test(preferences)).map(([, value]) => value);
  const category = categories.length > 1 ? 'multiple' : categories[0];
  location = location.replace(/^.+?(?:\s+at\s+|,\s*)(?=\d+(?:-\d+)?[a-z]?\s)/i, '');
  return { location: location.slice(0, 100), category, requestedRadius };
}

export function planSearch({ message, history, context }) {
  let choice = context.location_choice;
  const original = choice && history.findLast(item => item.role === 'user')?.content;
  const parsed = parseSearch(original || message);
  if (choice) parsed.location = choice.query;
  const followup = !parsed.location && (parsed.category || parsed.requestedRadius != null || /\b(?:there|same area|nearby)\b/i.test(message));
  if (followup && context.previous_search) {
    const previous = context.previous_search;
    choice = { query: previous.query, candidate_id: previous.candidate_id };
    parsed.location = choice.query;
    parsed.requestedRadius ??= previous.radius_m;
    parsed.category ??= previous.category;
  } else if (followup && !context.hotspot_id) {
    // Text-only clients can recover a prior query, but must choose again
    // if there is no server-issued candidate ID to disambiguate it.
    const prior = history.filter(item => item.role === 'user').map(item => parseSearch(item.content)).findLast(item => item.location);
    if (prior) {
      parsed.location = prior.location;
      parsed.requestedRadius ??= prior.requestedRadius;
      parsed.category ??= prior.category;
    }
  }
  const address = /^\d+(?:-\d+)?[a-z]?\s+.+\b(?:avenue|ave|street|st|road|rd|boulevard|blvd|broadway)\b/i.test(parsed.location);
  const system = /\b(?:nypl|public library)(?:,.*)?$/i.test(parsed.location);
  const pin = address || system || intersection(parsed.location) || followup;
  return { parsed, choice, original, followup, pinnedQuery: pin && parsed.location ? parsed.location : undefined };
}
