# Connect NYC

**Main:** [![build](https://app.travis-ci.com/gcivil-nyu-org/team2-mon-fall26.svg?branch=main)](https://app.travis-ci.com/github/gcivil-nyu-org/team2-mon-fall26/builds) [![coverage](https://coveralls.io/repos/github/gcivil-nyu-org/team2-mon-fall26/badge.svg)](https://coveralls.io/github/gcivil-nyu-org/team2-mon-fall26)

**Develop:** [![build](https://app.travis-ci.com/gcivil-nyu-org/team2-mon-fall26.svg?branch=develop)](https://app.travis-ci.com/github/gcivil-nyu-org/team2-mon-fall26/builds) [![coverage](https://coveralls.io/repos/github/gcivil-nyu-org/team2-mon-fall26/badge.svg?branch=develop)](https://coveralls.io/github/gcivil-nyu-org/team2-mon-fall26?branch=develop)

Connect NYC is an English-language web application that helps New York City residents, students, and visitors discover public Wi-Fi hotspots. It brings official NYC location information and clearly labeled community feedback together so people can compare places to connect before they visit.

## Project description

The core user journey is to browse a map, search or filter locations, and open a hotspot profile to see its provider, access information, ratings, and reviews. Public browsing does not require an account. Signed-in users can share and manage hotspot reviews, report availability, follow hotspots, and open their personal followed-hotspot list, and get in-app notifications about followed hotspots and moderation decisions. Community availability reports support reliability indicators and sorting. Contributors can flag inappropriate reviews, and administrators can inspect and moderate them. The public discussion forum supports Wi-Fi questions and conversations, threaded replies and helpful upvotes.

The application uses **Python 3.13, Django 5.2, and MySQL 8.4**. The frontend is built with Django templates, HTML, CSS, and JavaScript; Leaflet and OpenStreetMap provide the map. The current local demo runs as one web application and one database through Docker Compose.

For current implementation status, remaining work, and dated development history, see [docs/PROGRESS.md](docs/PROGRESS.md). Contributors and coding agents should also read [agents.md](agents.md).

## Implemented demo

The demo includes hotspot discovery, account access, hotspot reviews, administrator data maintenance, moderation, availability reports, hotspot following with notifications and a public discussion forum:

| Story | Demo behavior |
| --- | --- |
| [US01 / #8](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/8) | Browse official hotspots on an interactive map, select a marker, and see the corresponding location/provider information. |
| [US31 / #41](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/41) | Open the selected hotspot's public profile and read its existing ratings and reviews. |
| [US18 / #28](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/28) | See clearly separated, labeled official data and community feedback. |
| [US02–US05 / #9–#12](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/9) | Search by location, address or landmark, and filter by borough/neighborhood, provider and access type. Filters combine, can be removed one at a time, and show a message when nothing matches. |
| [US06–US10 / #16–#20](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/2) (E02) | Sign up, log in and log out. Visitors keep public browsing and are asked to sign in only to contribute, then returned to the hotspot they started from. Administrators get an admin-only area that contributors and visitors cannot open, even by direct URL. |
| [US16–US17 / #26–#27](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/4) (E04) | Administrators import official CSV data, browse/search stored records, edit fields and confirm removal from public discovery while retaining reviews and votes. |
| [US19–US21 / #29–#31](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/5) (E05) | Contributors flag inappropriate ratings and written reviews. Administrators inspect reports, confirm removal and review the moderation log. |
| [US22–US24 / #32–#34](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/6) (E06) | Contributors report Working or Unavailable. Profiles show recent reports and reliability when sufficient reports exist; discovery supports rating/reliability sorting. |
| [US25–US26 / #35–#36](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/7) (E07) | Signed-in users follow/unfollow an active hotspot and access their own list through My followed hotspots. If a session expires, login returns to the hotspot profile so the user can retry the action. |
| [US27 / #37](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/37) (E07) | An in-app Inbox with an unread count in the header. Followers get one summary per hotspot for new ratings/reviews and for availability reports, an alert when a followed hotspot may be down (and when it recovers), and notices about linked discussions and retirement. Authors and flaggers get moderation decisions. Selecting a notification opens the related hotspot, review or discussion. Rules: [docs/E07-NOTIFICATIONS.md](docs/E07-NOTIFICATIONS.md) (proposed, pending team agreement). |
| Review replies and votes (added for the final presentation) | Contributors vote written reviews helpful (▲) or not helpful (▼), and reply to them on the hotspot profile. Votes never change star averages. Replies use the same E05 checks, flags, holds and removals as discussion comments, and the review's author gets an in-app notice (can be switched off). |
| Settings and dark mode (added for the final presentation) | Signed-in users open **Settings** from the header to switch each notification category on or off (followed-hotspot updates, replies to their reviews, outcomes of content they flagged) and choose Light, Dark or Match my device. A sun/moon button in the header switches theme from any page. The dark stylesheet is generated from `site.css` by `scripts/build_dark_theme.py`. |
| Public user profiles (added for the final presentation) | Every contributor has a public page at `/users/<username>/`, linked from their name on reviews, replies, availability reports, discussions and the header. It shows totals (written reviews, helpful votes received, replies, availability reports, discussions, comments), earned badges and recent public activity. Held, removed and demo content never appears, and star-only ratings stay anonymous: only the owner sees their rating count. |
| Near me (added for the final presentation) | **Near me** on the map asks the browser for your location, then sorts hotspots nearest first, shows each one's distance in miles and marks your position on the map, framed with the five closest hotspots. "Nearest to me" is also a Sort option and works with every filter; `/api/hotspots/?sort=nearest&near=<lat>,<lng>` returns `distance_miles`. The results URL includes coordinates rounded to about 10 m. Sharing that URL shares the location, and the URL can appear in browser history and server access logs. Browsers share location only over HTTPS or on localhost. |
| Explore nearby places (E01 extension) | Select a hotspot and choose **Explore nearby** to browse cafes, libraries, bookstores, galleries and museums within 500 m, 1 km, 2 km, 5 km or 10 km. A separate map and distance-sorted list show local OpenStreetMap snapshot records, with venue websites and directions. The search is centered on the selected hotspot and does not request the visitor's location. These are nearby venues, not confirmed Wi-Fi coverage or current exhibition listings. See [nearby-place data and setup](docs/NEARBY-PLACES.md). |
| [US28–US30 / #38–#40](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/15) (E08) | Visitors browse discussions. Contributors start topics, post threaded replies and vote. Authors can edit or delete their own text. Deletion requires confirmation and preserves existing replies. Optional hotspot links keep discussions separate from reviews and ratings. |

The profile includes a small rating aggregation service for its dependency on US12 / #22 under E03; that story remains owned by Jiahao. US18 / #28 retains its E04 parent and is integrated into the E01 interface. Rating and review contributions (E03: create, edit, delete, helpful upvotes) are implemented. Implementation, issue closure and production acceptance are tracked separately in the progress record.

## Plan with Agent (local preview)

Open **`/agent/`** for an independent English chat and live map. A Pi-based service uses DeepSeek to call the existing Django discovery and POI tools; real location cards and map markers arrive as queries finish. The page supports stop, retry, source links and linked marker/card selection. Without a configured model key, it explicitly uses a limited **Search mode** backed by the same local records. See [Agent setup and boundaries](docs/AGENT.md) for the optional Compose service and private key configuration. Real DeepSeek tool calling and streamed recommendations have been verified locally; this increment has not been deployed to production.

## Upgrading existing review data

Migration `reviews.0002` adds one-review-per-user-per-hotspot and helpful-vote constraints. It checks for legacy duplicate review pairs before changing the schema. If the check fails, back up and explicitly resolve those records before retrying `migrate`; the migration does not delete or combine user content automatically.

## Run the demo

Prerequisites: Docker Desktop running and Python 3 available on the host. MySQL runs in its own container and does not use an existing host database.

```sh
python3 scripts/create_env.py
docker compose up --build --wait
docker compose exec web python manage.py seed_demo_reviews
```

Open **http://localhost:8000**. The environment script generates local secrets in an ignored `.env` file and never overwrites an existing file. The first start downloads images and builds dependencies. The command waits for both MySQL and the web page to be ready before returning; check `docker compose logs web` if startup fails. Migrations and static asset collection run at startup.

Suggested walkthrough:

1. Select a map marker or use **Choose a hotspot**. The adjacent panel changes to the same hotspot.
2. Open **View hotspot profile** and compare its official information with **Hotspot Reviews**.
3. Visit [Bryant Park](http://localhost:8000/hotspots/1344/) for three explicitly fictional demo ratings (average 4.0) and two written demo reviews.
4. Visit [Union Square](http://localhost:8000/hotspots/1343/) for the empty-rating/review state.

All viewing works without signing in. A profile directory remains available without JavaScript. Hotspots sharing coordinates remain distinct records and can be selected from the map popup or the chooser. If external map tiles cannot load, profile access and official data remain available.

Use **Nearby a place** to resolve an NYC landmark or address and find hotspots nearest first. Auto radius starts at 500 m and expands up to 5 km when fewer than five matches are available; manually chosen radii remain hard limits. The page shows the origin and actual search radius. External lookup requires explicit setup; see [Location search](docs/LOCATION-SEARCH.md).

**Keyword** search accepts provider names such as **City Tech** and the full name displayed for a hotspot. Existing keyword URLs retain their behavior. Map choices include the room or street location when available. A record number distinguishes choices that still have identical labels.

```sh
# Rebuild after editing source files; the default demo does not bind-mount code.
docker compose up --build --wait

# Stop the demo while preserving the MySQL volume.
docker compose down
```

For development, `compose.dev.yaml` mounts your checkout into the container and runs Django's auto-reloading development server with `DJANGO_DEBUG=1`, so code, template and static-file changes show up without rebuilding. Use it only on your own machine:

```sh
docker compose -f compose.yaml -f compose.dev.yaml up --build --wait
```

## Data and provenance

The existing team sample, `data/connectnyc_hotspots_sample.csv`, contains **36 official records across four boroughs**. It was acquired on October 14, 2026 from [NYC Wi-Fi Hotspot Locations](https://data.cityofnewyork.us/City-Government/NYC-Wi-Fi-Hotspot-Locations/yjub-udmw); the source snapshot was last updated on September 26, 2019. The sample is not the complete citywide dataset and does not indicate live connectivity.

The importer follows the team's [E01 data and field mapping](https://github.com/gcivil-nyu-org/team2-mon-fall26/wiki/E01-Data-and-Field-Mapping):

- `doitt_id` is the stable hotspot primary key. Matching coordinates do not imply duplicate records.
- Imports validate all rows before an atomic upsert. Re-importing updates official fields without replacing hotspots, removing absent rows, changing active status, or breaking review relationships.
- Borough comes from `boroname`; neighborhood comes from the 2010 NTA fields. `type` is access type, while `location_t` is the physical location type.
- Missing names receive a display fallback. Blank/zero source references and the `9999-09-09` activation sentinel become null.

Container startup seeds the bundled sample only when the hotspot catalog is empty. A restart preserves staff corrections and the source date. To deliberately refresh official data, use the administrator upload or run the import command. For another compatible CSV, first copy it into the container:

```sh
docker compose cp /absolute/path/hotspots.csv web:/tmp/hotspots.csv
docker compose exec web python manage.py import_hotspots /tmp/hotspots.csv --source-date 2026-10-16
```

`seed_demo_reviews` is optional and idempotent. It requires `DEMO_MODE=1`, creates inactive demonstration accounts with unusable passwords, and flags every sample contribution as fictional. Set `DEMO_MODE=0` and recreate the web service to hide those contributions from both pages and the JSON endpoint. The official CSV is never modified by seeding.

## Official data administration (E04)

Sign in with an administrator account, open **Admin → Manage hotspot data**, or visit `/manage/hotspots/`. Visitors are redirected to sign in; contributors cannot access management pages or submit management actions.

- **Import:** Upload a compatible UTF-8 NYC source CSV (maximum 5 MB) and its acquisition date. The bundled `data/connectnyc_hotspots_sample.csv` is a working example. The existing source column names are required. Every row is validated before a single atomic upsert, so invalid files leave the catalog unchanged. The page reports created and updated counts.
- **View:** Search the stored catalog by name, location, provider or NYC ID; filter Active/Retired records and browse pages of 50 rows.
- **Edit:** Correct official fields while keeping `doitt_id`, source object/reference identity and acquisition date unchanged. Public map/profile data reflects saved changes. Reimport may overwrite these corrections with official source values.
- **Remove:** Confirm removal to mark a record Retired (`is_active=False`). The map, search, filters, profile and contribution routes exclude it. Its ratings, reviews and helpful votes remain stored, and administrators can still view/edit the record.

Refresh is manual. Reimport does not remove omitted rows or reactivate retired records. There is no scheduled synchronization or restore workflow in this increment. The web form and CLI share the same importer; no schema migration is needed for E04. Production deployment and acceptance remain separate from local validation.

## Development and validation

Travis CI runs Black, Flake8 and the Django test suite against MySQL, then uploads coverage to Coveralls. See the [build history](https://app.travis-ci.com/github/gcivil-nyu-org/team2-mon-fall26/builds) and [coverage report](https://coveralls.io/github/gcivil-nyu-org/team2-mon-fall26?branch=develop). The coverage badge tracks `develop`; a separate main badge currently reports unknown. Coverage uses `--source=.` and includes tests and migrations.

The [Week 7 Sprint Plan](https://github.com/gcivil-nyu-org/team2-mon-fall26/wiki/Week-7-Sprint-Plan) links the Sprint Goal, production demo, points and retrospective in the required presentation order.

```sh
# Run the suite against MySQL, including database constraints and importer behavior.
sh scripts/test.sh

docker compose exec web python manage.py check
docker compose exec web python manage.py makemigrations --check --dry-run
```

The test helper grants the application user access only to its `test_<database>` schema inside the local Compose MySQL container, then runs Django's test runner. It does not expose the database port or pass root credentials to the web service. The test database is separate from the demo database.

To generate new migrations and save them to the checkout:

```sh
docker compose run --rm --volume "$PWD:/app" web python manage.py makemigrations
docker compose up --build --wait
```

Tests cover stable imports and review relationships, invalid-file rollback, shared coordinates, missing-source normalization, public read routes, hotspot-specific ratings/reviews, rating-only submissions, demo isolation, escaped review content, and database rating bounds.

## Community moderation (E05)

Hotspot ratings and reviews, forum posts, comments and replies share the E05 reporting and moderation workflow in `moderation/registry.py`.

**Automated checks** in `moderation/automod.py` run when a user submits or edits community content. Administrators review held contributions. Editing a held comment invalidates approval of the previous text.

| Tier | What triggers it | Result |
| --- | --- | --- |
| Block | External links, email addresses, phone numbers, and terms in `MODERATION_BLOCKED_TERMS`. Official `.gov`, `.edu` and `nypl.org` sources are allowed. | The form explains the error and keeps the author's draft. |
| Hold | Promotional wording, profanity, duplicate text, ALL-CAPS, heavy repetition, more than 3 reviews in 10 minutes, or an author with 2+ removed reviews | Saved but hidden from the public and the average until an administrator approves or removes it. The author sees "Awaiting moderator approval". Edits are re-checked, and a held review stays held after editing. |
| Trust | 3+ published reviews at least 24 hours old, none ever removed | Skips the caps, repetition and posting-speed rules. Spam, profanity and duplicate checks still apply. |
| Community auto-hide | 3 distinct reporters whose accounts were at least 24 hours old when they flagged a public item | Hidden until an administrator decides. Flags from newer accounts also reach the queue. |

The full policy and acceptance criteria are in [docs/E05-MODERATION-POLICY.md](docs/E05-MODERATION-POLICY.md) (proposed, pending team agreement). Star-only ratings follow the same posting-speed and account-history rules as written reviews. Thresholds live in `config/settings.py`. The optional `MODERATION_BLOCKED_TERMS` environment setting accepts a comma-separated list.

- Signed-in contributors can flag another person's published rating or written review from the hotspot profile. They choose a reason and may add details. Each user can flag an item once. Public star-only entries omit the rater's name. Helpful votes apply to written reviews.
- **Inspect (administrators):** **Admin → Open moderation** or `/manage/moderation/` opens on **Held for review** (why each item was held, Approve/Remove, select-all, bulk approve, and bulk remove with a confirmation step). The other tabs are flagged public content (type, link to the original, flag count, reasons, notes), recent ratings and reviews, and the moderation log. Contributors get 403.
- **Remove (administrators):** Confirm and choose a moderation reason. The review is deleted from public pages and the hotspot average updates; the log keeps a snapshot of the text, the reason, the note and the administrator. Administrators never edit text. **Dismiss flags** closes flags without changing the content.

## Notifications (E07 US27)

In-app only: the **Inbox** (`/inbox/`) and an unread count in the header. Notifications are created when content becomes public; there is no email.

- **Followed hotspots:** one unread summary per hotspot for new ratings/reviews and for availability reports (the count grows until it is read), linked discussions, and retirement. An **availability alert** is sent when a followed hotspot may be down (3 people report Unavailable within 24 hours, or reliability falls below 50%), and a "working again" notice at 70%. Alerts fire only on those changes of state.
- **Moderation:** authors hear when their review is held, hidden by flags, approved or removed (with the reason, never the flagger). Flaggers hear the outcome.
- Users are never notified about their own actions. Followed-hotspot types can be switched off in `/inbox/preferences/`; moderation notices and retirement are always sent. Alert thresholds are `AVAILABILITY_ALERT_*` settings in `config/settings.py`.

The full rules and the reasoning behind them are in [docs/E07-NOTIFICATIONS.md](docs/E07-NOTIFICATIONS.md) (proposed, pending team agreement).

## Project structure and integration points

```text
config/             Django settings, URL routing, WSGI/ASGI entry points
hotspots/           Official location model, importer, public views and map API
  templates/        English map and profile pages
  static/hotspots/  Responsive styles and map selection logic
reviews/            Review model, shared rating summary and demo seed command
accounts/           E02 sign-up/login/logout, roles, shared access checks, admin area
moderation/         E05 content flags, administrator moderation view, removal log
notifications/      E07 US27 Inbox, notification rules, preferences and availability alerts
templates/          Project-wide templates (403 page)
data/               Team-provided official CSV sample and data verification script
scripts/            Local environment generation and MySQL test helper
docs/PROGRESS.md     Epic/story status, next steps, and dated development archive
agents.md            Instructions for maintaining the project progress record
```

`Hotspot` owns official fields. `Review` links to a hotspot and Django's user model; rating-only entries have an empty body and still count toward the average. `reviews.services` provides the read-side summary. Reviews are escaped in templates and map labels are inserted as text.

Public routes:

| Route | Purpose |
| --- | --- |
| `/` | Interactive map and selected hotspot preview |
| `/hotspots/<doitt_id>/` | Official profile and that hotspot's community feedback |
| `/api/hotspots/` | Active hotspot records, profile URLs, and rating summaries as JSON |
| `/accounts/signup/`, `/accounts/login/` | Account registration and login (both accept a safe `?next=` return path) |
| `/accounts/logout/` | Log out (POST only, from the header button) |
| `/manage/` | Administrator-only area; visitors are sent to log in, contributors get 403 |
| `/manage/hotspots/` | Administrator stored-record list, search and status filter |
| `/manage/hotspots/import/` | Administrator CSV upload/import |
| `/manage/hotspots/<doitt_id>/edit/` | Administrator official-field editing |
| `/manage/hotspots/<doitt_id>/remove/` | Confirmation and POST-only retirement |
| `/content/review/<id>/flag/` | Contributor flag form for a written review |
| `/manage/moderation/` | Administrator moderation view (`?tab=held` default, `flagged`, `recent`, `log`) |
| `/manage/moderation/review/<id>/approve/` | POST-only: publish a held review |
| `/manage/moderation/bulk/` | POST-only: approve or remove the selected items |
| `/manage/moderation/review/<id>/remove/` | Confirmation and removal with a moderation reason |
| `/manage/moderation/review/<id>/dismiss/` | POST-only flag dismissal |
| `/inbox/` | Signed-in user's notifications (`?show=unread` filter) |
| `/inbox/<id>/open/` | Mark one notification read and open its hotspot, review or discussion |
| `/inbox/mark-all-read/` | POST-only: mark all notifications read |
| `/inbox/preferences/` | Choose which followed-hotspot notifications to receive |

The map and `/api/hotspots/` accept `q`, `borough`, `neighborhood`, `provider`, `type` and `sort`. Choosing a borough narrows the neighborhood list and clears an earlier neighborhood from another borough. Use `sort=rating` for highest ratings first, `sort=rating_asc` for lowest first, or `sort=reliability`. Unrated hotspots appear after rated ones in either rating order.

Jiahao can extend the active-hotspot queryset and map interface for search/filter stories. The data team can continue supplying compatible CSVs and refining the ERD without changing hotspot IDs. New review-writing workflows should reuse the `Review` model and shared summary service.

## Accounts and roles (E02)

Accounts use Django's built-in user model and session login. Passwords are stored only as salted PBKDF2-SHA256 hashes, and the existing password validators apply at sign-up. Usernames and emails are unique regardless of letter case.

The public and Django admin login forms share a MySQL counter per username. Five consecutive failed sign-ins start a two-minute cooldown. A countdown shows when the button will unlock. Refreshing the page or switching browsers leaves the deadline in place. A successful login clears earlier failures. Counts below five expire after 24 hours without a failure.

| Role | Who | Can |
| --- | --- | --- |
| Visitor | Not signed in | Browse the map, search, filter and read reviews |
| Contributor | Any active account; sign-ups join the `Contributors` group | Contribution features (E03 and later) |
| Administrator | Superusers and members of the `Administrators` group | Everything above, plus `/manage/` and Django admin |

Create the first administrator with `python manage.py createsuperuser`, or promote an existing account with `python manage.py set_administrator <username>` (use `--revoke` to undo). In Docker, prefix these with `docker compose exec web`.

New views should enforce roles with the shared helpers in `accounts/permissions.py` rather than ad hoc checks:

```python
from accounts.permissions import administrator_required, contributor_required

@contributor_required        # E03 review create/edit/delete: visitors go to login and come back
def create_review(request, pk): ...

@administrator_required      # E04/E05 admin tools: contributors get 403, even by direct URL
def import_records(request): ...
```

Class-based views can use `ContributorRequiredMixin` and `AdministratorRequiredMixin`. Templates receive `user_role` (`visitor`, `contributor` or `administrator`) and `user_is_administrator`. The hotspot profile's contribution prompt lives in `hotspots/templates/hotspots/_contribute.html`; E03 / US11 connects its signed-in branch to the review form.

To enable HTTPS on Elastic Beanstalk, first verify a public hostname with a valid certificate and a working HTTPS listener. Configure the load balancer to check `/healthz/` and to set the forwarded protocol itself. Set `DJANGO_CSRF_TRUSTED_ORIGINS` to the public HTTPS origin and `DJANGO_BEHIND_HTTPS_PROXY=1` when only the trusted proxy can reach Django. Then set `DJANGO_ENFORCE_HTTPS=1`. Django redirects HTTP requests to HTTPS, marks session and CSRF cookies Secure, and sends a one-hour HSTS policy. The HTTP health probe remains available. Verify redirects, cookies, and login on the target environment before closing #97. [Elastic Beanstalk HTTPS configuration](https://docs.aws.amazon.com/elasticbeanstalk/latest/dg/configuring-https.html)

## Runtime notes

The local demo runs one Django web service with Gunicorn/WhiteNoise and one MySQL service. Leaflet 1.9.4 is vendored with its license; map tiles come from OpenStreetMap with visible attribution. Internet access is needed for the map background, not for the stored hotspot records.

The repository includes Travis CI and Elastic Beanstalk deployment configuration. Pull-request builds skip deployment; successful `develop` and `main` builds target integration and production respectively when the required AWS credentials are available. Local Docker validation and a successful deployment command do not replace checking the running production application. Production needs HTTPS, correct allowed hosts, secure cookies, managed secrets and a persistent MySQL database. Keep `DJANGO_DEBUG=0` and `DEMO_MODE=0` outside a clearly identified demo environment.
