# Project progress

Last updated: **December 14, 2026**.

This document records implementation progress, remaining work, and development history for Connect NYC. GitHub and ZenHub remain the sources for requirements, assignments, and workflow status. Update this record as work progresses; preserve the dated archive below.

## E01 extension — Agent discovery

**December 14 integration candidate.** The Agent separates its opening sentence, live search activity and streamed answer. Follow-ups reuse the selected location and explicit radius until the user changes them. The shared resolver recognizes qualified landmarks, numbered venue addresses, street intersections and library branches. See the [Agent guide](AGENT.md) and [location search guide](LOCATION-SEARCH.md). The changes on `fix/agent-location-turns` target `develop` for integration testing.

The first implementation used `boqing-city-agent` and included nearby places. `/agent/` provides an independent English conversation and live map. A Pi Agent Core service is configured for DeepSeek and calls four bounded, read-only Django tools. Tool results immediately render source-backed hotspot and venue cards; the page supports stop, retry and responsive layouts. Existing hotspot profiles can pass their hotspot as context.

All 426 Django tests and 21 Node tests passed. Browser acceptance verified real local search, map/card selection, attribution and the narrow layout. The Pi loop was tested with a mocked provider stream and then with a real DeepSeek request: it resolved Bryant Park, searched hotspots, read the profile, queried nearby bookstores and streamed an English recommendation. The API key is saved only in the ignored local `.env` with mode 0600. [Setup and behavior](AGENT.md).

The shared Agent and place search reached develop through [PR #119](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/119). [PR #124](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/124) reconciled the separate place-search release. [PR #125](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/125) merged develop into main. See [Agent activation](AGENT.md#dev-environment-activation) for environment settings.

## E01 extension — Search near a place

The team accepted **Nearby a place** on integration on December 8. [PR #122](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/122) released it to main independently of the Agent.

A submitted NYC landmark or address becomes a verified search origin. Results use distance filtering and nearest-first ordering while retaining borough, neighborhood, provider and access-type filters. Auto radius expands from 500 m to at most 5 km toward five matches; explicit radii from 500 m to 10 km stay fixed. Ambiguous locations require a choice, broad streets need a more specific location, and existing keyword links retain their behavior. [Configuration and behavior](LOCATION-SEARCH.md).

The independent release passed 436 tests on isolated MySQL 8.4 with 99% coverage under the existing `--source=.` scope (tests and migrations included). Black, Flake8, Django system/migration checks and JavaScript syntax checks passed. The team subsequently verified the production release. Original Story estimates and issue closure are unchanged.

## E01 extension — Explore nearby places

Merged into main through [PR #118](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/118) at `7448a8b`, following the develop merge in [PR #116](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/116). A selected hotspot links to a nearby-places section with cafes, libraries, bookstores, galleries and museums, category/radius controls, a distance-sorted list, map selection, source links and directions. The hotspot's coordinates are the search origin; browser geolocation is not requested. Gallery and museum venues are covered; current exhibition schedules are outside this increment.

An independent `places` table holds 4,082 OpenStreetMap objects from a documented December 7 snapshot. The public API reads MySQL; no runtime request to public Overpass is needed. Initial container startup seeds an empty catalog, while restarts preserve existing data. [Behavior and maintenance](NEARBY-PLACES.md) · [Data provenance](../data/places/README.md).

The release included the testing-party fixes from #111 and #112. Story estimates and earlier issue closures are unchanged.

## Current testing-party handoff — November 23, 2026

[Release #114](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/114) shipped the fixes for #94, #98, #100 and #107 from #110. [PR #111](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/111) covers 13 more testing reports, including two duplicates, and the lowest-rating sort requested in #105. [PR #112](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/112) covers #95 and #104. Integration verification is the acceptance step for these two PRs. Production HTTPS (#97) is a separate deployment handoff.

## Final-presentation features — November 23, 2026

Lin's four final-presentation features are tracked together in [PR #113](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/113), targeting `develop`. The original sprint records retain their estimates. Deployment and acceptance of these additions are tracked separately.

- **Review replies and votes:** written reviews take helpful (▲) and not-helpful (▼) votes and replies. Downvotes change the accepted US15 rule ("no downvotes"); votes still never affect star averages. Replies are an E05 flaggable type with the comment rules, and review authors get an in-app notice.
- **Settings and dark mode:** `/settings/` holds every notification category (two new: replies to my reviews, outcomes of content I flagged) and a Light / Dark / Match my device theme; the header has a theme switch. `/inbox/preferences/` redirects to it.
- **Public user profiles:** `/users/<username>/` with totals, badges and recent public activity, linked from author names site-wide.
- **Near me:** browser location sorts hotspots by distance with distances and a location marker. Geolocation needs HTTPS (or localhost): confirm the production URL serves HTTPS before demonstrating it there.

## PR #85 release repair — November 16, 2026

PR #85 promoted map clustering and forum moderation to main at `6322569`. Travis PR build #71 and main build #72 each failed one of 294 tests: the map asset-order test expected unhashed filenames, while the correctly rendered page used manifest-hashed static URLs. This prevents successful release validation; merging #85 alone does not establish production deployment.

The repair resolves the test's expected URLs through Django's configured static storage, preserving checks for Leaflet, the clustering plugin, its CSS, and map-script order. The separate profile test still excludes clustering. Runtime code, migrations and CI gates are unchanged. See the dated validation entry below; the repair still needs independent review, merge and successful CI, followed by synchronization to develop and deployment verification.

## Current release and presentation record — November 2, 2026

PR #71 merged at `595330032ec5bb890ca25969e73eb9f6cca57cca`. Main and develop have identical file contents; main has two additional merge-history commits. [Main Travis build 279108564](https://app.travis-ci.com/github/gcivil-nyu-org/team2-mon-fall26/builds/279108564) passed all 223 tests and completed the configured production deployment stage. Production read-only checks show following, availability, review flagging, the administrator moderation queue/log and the discussion forum. Full write/decision acceptance remains separate from those observations.

The Week 7 milestone records **8 of 8 Stories closed and 11 closed points**. E05 US19–US21 and E06 US22–US24 are closed. E07 US25/US26 passed production acceptance on November 2 and are closed without point estimates; their GitHub status was rechecked on November 8. E08 US28–US30 are merged additional implementation, tracked separately from the eight-story milestone and moved to Review/QA. The original Sprint Planning forecast was not recorded; no retrospective estimate is substituted for it.

The [Week 7 Sprint Plan](https://github.com/gcivil-nyu-org/team2-mon-fall26/wiki/Week-7-Sprint-Plan) follows the required eight-part presentation order. The README and Wiki show main CI and develop coverage badges. The verified develop badge reports 98%; the main coverage badge returns unknown. Coverage includes tests and migrations under the configured `--source=.` scope.

Week 6 remains accepted and complete: Boqing confirmed production on October 26, all 11 Stories closed, and the nine estimated Stories completed 19 of 19 points. Older review entries below preserve the state at the time they were written.

## E07 US27 notifications — November 8, 2026

US27 in-app notifications merged into `develop` through PR #77 and are being reviewed for production in [PR #78](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/78). Followers receive review/report summaries, availability alerts, linked discussions and retirement notices; authors and flaggers receive moderation decisions. Channel, timing and preference rules are documented in [E07-NOTIFICATIONS.md](E07-NOTIFICATIONS.md).

Review reproduced duplicate summaries and duplicate outage alerts under simultaneous requests. The follow-up fix serializes these writes with MySQL row locks and adds two regression tests. All **266 tests passed on isolated MySQL 8.4**, with Black, Flake8, Django system checks and migration consistency checks passing. The fix still requires an independent PR approval before merging into `develop`; production promotion and acceptance remain pending. US27 is not closed.

## E07 production PR — November 2, 2026

[PR #62](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/62) promotes US25/US26 from the E07 branch to `main`. It synchronizes the existing main/E04 changes, preserving all administrator data-management routes, and fixes the expired-session follow/unfollow login return. These POST-only actions now send visitors back to the hotspot profile after sign-in so they can retry. US27 notifications remain unimplemented. Merge, CI/deployment completion and production acceptance are separate states; see the dated validation entry below.

The earlier milestone notes below are retained as historical context. E04 is already included in main `6510446`; this PR does not introduce a second E04 implementation. E05/E06 work on `develop` is outside this E07 production PR.

## Earlier milestone record

E01 discovery is integrated in `main` through PRs #47 and #48. The E01 Epic, source-label story #28, and data/acceptance support tasks #42 and #43 are closed. The production deployment was recorded in PR #50; this review does not verify which revision is currently deployed.

E02 account registration and access (US06–US10) merged through [PR #52](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/52) on October 24 (New York time). E03 review creation, editing, deletion and helpful votes merged through [PR #53](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/53) on October 26. E02/E03 Epic and Story workflow closure and deployed acceptance remain separate from code implementation.

The October 26 review passed **92 automated tests against isolated MySQL 8.4**, Django system checks and migration consistency checks. Browser checks covered registration and return to the hotspot, review validation, creation, editing, rating updates, helpful vote add/remove, and deletion confirmation/cancellation. Actual deletion and ownership protections are covered by the automated tests.

E04 administrator import/list/edit/retirement (US16–US17, Boqing) is implemented in [PR #54](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/54) on `boqing-E04-US16-17`. The integrated suite passed **114 tests on isolated MySQL 8.4**; Django system and migration consistency checks passed. The author self-review and independent code-review pass found no remaining blockers. GitHub requires an approval from another account before merge, and automatic merge is disabled; production deployment and acceptance are also pending. The original Week 6 forecast remains 19 points for nine E02/E03 stories; the two E04 stories were added on October 26 without retrospective point estimates.

## Epic overview

| Epic | Implementation status | Remaining scope |
| --- | --- | --- |
| [E01 — Finding a Wi-Fi Hotspot](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/1) | Original scope remains closed. POI and place search reached main through #118 and #122. Agent reached develop in #119 and main in #125. Search and follow-up fixes are ready for integration review. | Review the new branch for develop, apply `places.0002` and check the search flows on integration. |
| [E02 — Account Registration & Access](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/2) | Accepted and closed in Week 6; production confirmed by Boqing on October 26 | Preserve account and permission regressions. |
| [E03 — Rate & Review Hotspots](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/3) | Accepted and closed in Week 6, including helpful votes | Preserve rating/review ownership and moderation behavior. |
| [E04 — Maintain Official Hotspot Data](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/4) | PR #54 merged; accepted and closed in Week 6 | Scheduled refresh and restoration remain outside the current increment. |
| [E05 — Moderate Community Content](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/5) | US19–US21 closed; PR #60 promoted to main through #67; production moderation interface visible | Complete the deployed reporting/decision journey. Reviews, discussion posts and comments are registered (forum moderation added Nov 15 on `linj-E05-forum-moderation`, not yet merged). |
| [E06 — Report Availability & Assess Reliability](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/6) | US22–US24 closed (11 points); implementation and #68 login-return fix merged into main | Complete deployed submission checks. Seating/accessibility tags remain unimplemented. |
| [E07 — Follow Hotspots & Receive Updates](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/7) | US25/US26 accepted and closed; US27 merged into develop through #77 | Merge the reviewed notification concurrency fix, complete PR #78 promotion, and verify US27 in production. |
| [E08 — Discussion Forum & Community Interaction](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/15) | US28–US30 merged in #64 and synchronized in #66; moved to Review/QA | Complete deployed topic/reply/vote acceptance. E05 flagging/holds/moderation for posts and comments implemented Nov 15 (unmerged). |

## User Story progress

“Implemented” means the specified demo behavior exists and has been checked. “Partial” means supporting code exists but the complete story or its acceptance verification remains outstanding. “Not implemented” does not imply that no planning or design work has been done.

### E01 — Discovery and profiles

| Story | Owner | Status and remaining work |
| --- | --- | --- |
| [US01 / #8 — Interactive map](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/8) | Boqing | Implemented. Official markers, matching preview/profile links, distinct selection for shared coordinates, and clustering promoted in PR #85. Map choices now include room or street descriptions and use a record ID for identical locations (#98). |
| [US02 / #9 — Location search](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/9) | Jiahao | Merged in PR #48. Free-text `q` search matches each word across name, provider, address/description, neighborhood, borough and ZIP (#94). Matching markers only, "X of Y hotspots match" count, and a separate no-match message. Existing keyword URLs remain supported. Nearby-place search uses verified origins with adaptive or explicit radii. December 14 local changes cover qualified landmarks, numbered addresses, street pairs, library choices and follow-up searches. Original Story ownership and points are unchanged. |
| [US03 / #10 — Borough/neighborhood filters](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/10) | Jiahao | Merged in PR #48. `borough` and `neighborhood` (2010 NTA name, grouped by borough) filters; each can be selected, changed, or removed with its chip or "Clear all". The selected borough scopes the neighborhood choices on the map. The map and API clear a known neighborhood from a different borough (#89, #93, #102). |
| [US04 / #11 — Provider filter](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/11) | Jiahao | Merged in PR #48. `provider` filter using the same select/change/remove behavior. |
| [US05 / #12 — Hotspot-type filter](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/12) | Jiahao | Merged in PR #48 against the official `type` field (`access_type`: Free, Limited Free, Partner Site), labelled "Access type". Team to confirm whether a grouped `location_type` filter is also wanted. |
| [US31 / #41 — Profile and existing reviews](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/41) | Boqing | Implemented. Public official profile, hotspot-specific reviews, average/no-rating state, and explicit demo labels. |

E01 also integrates US12 / #22 from E03 and US18 / #28 from E04. Their original Epic parents and owners remain unchanged.

### E02 — Account access

Owner: Jiahao (Week 6). All five stories are implemented and merged through PR #52.

| Story | Status and remaining work |
| --- | --- |
| [US06 / #16 — Sign up](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/16) | Accepted and closed. Merged in PR #52. Sign-up validates the username, email and password, gives specific duplicate-field errors, and signs new contributors in immediately. The team reviewed the resulting account-existence disclosure and closed [#96](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/96) as not planned on November 23. |
| [US07 / #17 — Log in](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/17) | Accepted and closed. Merged in PR #52. Incorrect credentials receive a generic message. QA follow-up [#95](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/95) adds a two-minute cooldown on the fifth consecutive failure, shared by public and admin login. Local verification complete. Integration acceptance pending. |
| [US08 / #18 — Log out](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/18) | Accepted and closed. Merged in PR #52. Header Log out button (POST) ends the session, returns to the map with a message, and contribution views redirect to login afterwards. |
| [US09 / #19 — Sign-in for contributions](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/19) | Accepted and closed. Merged in PR #52 for the E02 side. Public pages stay anonymous. Profiles show a "Rate this hotspot" prompt that sends visitors to log in or sign up and returns them to `#contribute`. `contributor_required` gives any contribution view the same login-and-return behavior. PR #53 integrates the E03 form entry point; registration and return to the hotspot were checked locally on October 26. Report/flag actions belong to E05. |
| [US10 / #20 — Administrator access](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/20) | Accepted and closed. Merged in PR #52. Visitor/contributor/administrator roles (superuser or `Administrators` group). `/manage/` and the Admin header link are administrator-only; contributors get 403 even by direct URL and cannot use Django admin. `set_administrator` command grants or revokes the role. E04/E05 tools should use `administrator_required`. |

### E03 — Hotspot ratings and reviews

| Story | Status and remaining work |
| --- | --- |
| [US11 / #21 — Rate/review a hotspot](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/21) | Accepted and closed. Implemented (code + automated tests). Signed-in contributors choose 1–5 stars and an optional review (max 2,000 characters) at `/hotspots/<id>/review/`; saved against the hotspot and the user. One review per user per hotspot (database constraint); a second attempt goes to edit. Visitors are redirected to log in. Star-only submissions follow the same posting limit as written reviews (#100). |
| [US12 / #22 — Average rating](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/22) | Read-side implemented; Jiahao retains ownership. Owner acceptance test merged in PR #48 and rechecked with E03: 1 and 3 → 2.0; add 5 → 3.0; edit 1 to 4 → 4.0; delete 5 → 3.5; unrated hotspot shows "No ratings yet" and a null API average. Contribution UI is implemented in PR #53. |
| [US13 / #23 — Edit own rating/review](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/23) | Accepted and closed. Implemented (code + automated tests). Edit link only on the author's own entries; `/reviews/<id>/edit/` returns 404 for other users and for demo reviews. Averages update from the saved rating. |
| [US14 / #24 — Delete own rating/review](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/24) | Accepted and closed. Implemented (code + automated tests). Delete link only on own entries; a confirmation page precedes a POST-only delete; other users get 404; averages update. |
| [US15 / #25 — Helpful-review upvotes](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/25) | The accepted story delivered helpful upvotes. PR #113 adds a “Not helpful” option for written reviews. A contributor can switch or remove their vote. Authors cannot vote on their own reviews. Neither direction changes the star average. After an expired session, sign-in returns the voter to the hotspot reviews so they can retry (#108). |

### E04 — Official data

| Story | Status and remaining work |
| --- | --- |
| [US16 / #26 — Import/view official records](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/26) | Accepted and closed. Implemented by Boqing. Administrator CSV upload and paginated/searchable Active/Retired list; shared atomic importer validates the whole file, preserves IDs and contribution links, and reports created/updated counts. Merged in PR #54; production acceptance confirmed by Boqing on October 26. |
| [US17 / #27 — Update/remove records](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/27) | Accepted and closed. Implemented by Boqing. Allowlisted editing preserves identity/acquisition date; confirmed POST retires the record, hiding public discovery and contribution routes while retaining reviews/votes. Reimport and edits never reactivate retired records. Container restarts preserve staff edits and source dates (#107). Merged in PR #54; production acceptance confirmed by Boqing on October 26. |
| [US18 / #28 — Official/community labels](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/28) | Implemented by Boqing and integrated into E01. Official fields, source dates, community feedback, and fictional demo contributions are visibly distinguished. |

### E05–E08 — Remaining community features

| Epic | Story | Status |
| --- | --- | --- |
| E05 | [US19 / #29 — Review content and flags](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/29) | Story closed; implemented in PR #60 and promoted to main through #67. `/manage/moderation/` (administrators only; contributors get 403) opens on **Held for review** (automated holds and community auto-hides, with Approve/Remove and bulk actions) and also has flagged content (type, link to the original, flag count, reasons, notes), recent ratings and reviews (newest 50 per page, including rating-only entries, with open-flag counts), and the moderation log. Linked from `/manage/`. |
| E05 | [US20 / #30 — Remove violations](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/30) | Story closed; implemented in PR #60 and promoted to main through #67. Removal requires a confirmation page and a moderation reason (proposed list in `moderation.models.Reason`; team to confirm). The review is deleted, so it leaves public pages and the average recalculates; a `ModerationRecord` keeps a text snapshot, reason, note, flag count and administrator. Administrators cannot edit text. "Dismiss flags" closes flags without changing content and is logged. |
| E05 | [US21 / #31 — Flag inappropriate content](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/31) | Story closed; implemented in PR #60 and promoted to main through #67 for hotspot reviews. Signed-in contributors see a Flag link on other users' published written reviews and star-only ratings (#100) and choose a reason ("Something else" requires details). One flag per user per item, enforced by a database constraint; authors cannot flag their own reviews; visitors are sent to log in. Flags close automatically if the author deletes the review. E08 forum content uses the same flow once registered. All flags reach moderation. Automatic hiding counts distinct reporters whose accounts were at least 24 hours old when they flagged (#106). |
| E06 | [US22 / #32 — Report Working/Unavailable](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/32) | Story closed (3 points). Working/Unavailable reporting and #68 safe login-return fix are merged into main. Production controls are visible; deployed submission acceptance remains to be completed. |
| E06 | [US23 / #33 — Reliability and report recency](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/33) | Story closed (5 points). Reliability and report recency are merged into main; the three-reporter threshold and 30-day reporting window are retained. |
| E06 | [US24 / #34 — Sort by rating/reliability](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/34) | Story closed (3 points). Rating and reliability sorting shipped in the original story. PR #113 adds distance sorting to the map and API. Browser geolocation requires a secure context or localhost. PR #111 adds lowest-rating order and places unrated hotspots last (#105). |
| E07 | [US25 / #35 — Follow/unfollow](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/35) | Accepted in production on November 2 and closed. Follow/unfollow updates only the relationship, preserves the hotspot/reviews, and safely returns visitors after login. Visitors see a login-to-follow link on the profile (#90). |
| E07 | [US26 / #36 — My followed hotspots](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/36) | Accepted in production on November 2 and closed. Verified the personal list, correct profile link and helpful empty state after unfollowing. |
| E07 | [US27 / #37 — Notifications](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/37) | Merged into develop through PR #77; production promotion is PR #78, pending the reviewed concurrency fix. In-app Inbox at `/inbox/` with header unread count, All/Unread filters, "Mark all as read" and per-type opt-outs at `/inbox/preferences/`. Followers get one unread summary per hotspot for new ratings/reviews (counted once, when public) and for availability reports; a "may be down" alert when 3 people report Unavailable within 24 hours or reliability falls below 50%, and a "working again" notice at 70%; linked discussions; and hotspot retirement. Authors and flaggers get moderation notices (held, hidden by flags, approved, removed with reason; flag outcome). Opening marks read and goes to the content, or back to the Inbox if it is gone. Rules in [E07-NOTIFICATIONS.md](E07-NOTIFICATIONS.md) await team agreement; not estimated. |
| E08 | [US28 / #38 — Browse/create discussion topics](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/38) | Review/QA; merged into main through PR #64, with integrated CI passing 223 tests. Production write acceptance remains open. Public discussion listing and detail; signed-in contributors create questions or discussion topics, optionally linked to an active hotspot. Authors can search active records by name, location or ID, page through matches and keep their draft (#91, #101). Topics retain a retired hotspot's name without linking to its withdrawn profile (#109). |
| E08 | [US29 / #39 — Comments and replies](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/39) | Review/QA; merged into main through PR #64, with integrated CI passing 223 tests. Production write acceptance remains open. Contributors add comments and threaded replies; public visitors can read them. Invalid comments and replies keep the draft, its parent and an inline error (#88). |
| E08 | [US30 / #40 — Forum upvotes](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/40) | Review/QA; merged into main through PR #64, with integrated CI passing 223 tests. Production write acceptance remains open. One toggleable helpful upvote per user on posts/comments; no self-votes or downvotes. Separate from E03 review votes and star ratings. |
| E08 | US28/US29 follow-up [#104 — Manage your own forum content](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/104) | Authors can edit their discussion text and comments, or confirm deletion. Existing replies survive. Edits still go through E05 moderation. Verified locally. Integration acceptance pending. |

## Support and planning

| Item | Current record |
| --- | --- |
| [#42 — Data, mapping and ERD](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/42) | Kavya and Suvan. Issue closed; the data Wiki includes the ERD added October 19. Some original checklist text remains stale. |
| [#43 — Acceptance checks and demo verification](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/43) | Xiaoqi. Issue closed October 19 for the E01 increment. E02/E03 deployed acceptance is a separate follow-up. |
| [#45 — Week 4 design and backlog goal](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/45) | Closed Week 4 planning/design issue; retained as historical sprint work. |
| [#13 — Previous requirements sprint goal](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/13) | Closed planning issue. |
| [#14 — Superseded E08 entry](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/14) | Closed duplicate; active E08 is #15. This is not evidence of an implemented forum. |

Closed test issue #44 is excluded from product completion progress.

## Next development steps

1. Complete the production contribution/moderation and E07/E08 acceptance journeys against the current release. Prepare suitable demonstration content and close Stories only after their acceptance checks pass.
2. Obtain independent approval for the US27 concurrency fix, merge it into develop, and recheck PR #78 CI before production promotion. Verify notification preferences, delivery and target links in production before closing US27. US25/US26 are already accepted and closed.
3. Resolve main-specific Coveralls attribution. The current working coverage badge tracks develop; keep the existing CI formatting, linting and MySQL regression suite.
4. Record the original forecast and estimates during Sprint Planning. Keep added work explicit, maintain the Wiki/milestone records and add one tab per sprint to the cumulative retrospective report.
5. Preserve E03 hotspot-review, E08 discussion and E05 shared-moderation boundaries when planning forum reporting integration.

## Development archive

### November 23, 2026 — Combined testing-party verification for PRs #111 and #112

The combined changes passed all 380 Django tests on MySQL 8.4 with production static-file settings. Coverage was 99% under the repository's CI configuration. Black, Flake8, Django checks and the migration consistency check passed. Upgrading a database that already had the user-settings migration preserved its existing dark-theme preference and applied the login cooldown migration. The 17 focused tests covered the login cooldown, forum author controls and HTTPS configuration.

[PR #111](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/111) tracks eleven distinct reports plus duplicate borough-filter reports #93 and #102. [PR #112](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/112) tracks #95 and #104. The target is `develop` and its integration instance. The individual reports record integration acceptance. The production HTTPS handoff remains with the deployment teammate in [#97](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/97#issuecomment-7114608485). The team retained the US06 signup behavior in #96 and deferred the remaining requests in #105.

### November 23, 2026 — Testing fixes integrated with the final-presentation features

PR #111 preserves the location and rating sort options, the guest vote return path, and the two-way review votes from #113. The review-reply regression now checks that a new account's flag enters the queue and that three eligible reporters trigger automatic hiding. All 363 Django tests passed on MySQL 8.4 with manifest static files. Black, Flake8 and the migration consistency check passed.

### November 23, 2026 — Second testing-party bug-fix batch

| Area | Reports | Verified behavior |
| --- | --- | --- |
| Hotspot profiles and forum links | #90, #108, #109 | Visitors can sign in from Follow and return to the same profile. An expired Helpful vote returns to the reviews section for an explicit retry. Retired hotspot names remain readable on both forum pages and have no profile link. |
| Discovery and navigation | #89, #93, #102, #103 | Neighborhood choices follow the borough. Old links carrying a neighborhood from another borough recover on the map and API. Explore map and About the data remain visible on a phone. |
| Forum contributions | #88, #91, #101 | Search active hotspots by name, location, borough or record number. Matches are paginated and distinguish rooms and records. The post draft survives each search. An invalid comment or reply retains its text, reply target and inline error. |
| Moderation | #92, #99, #106 | Common prose, declared SSIDs and official library links pass validation. External domains are checked regardless of case. Every flag reaches moderators. Automatic hiding requires three reporters who each met the 24-hour account-age threshold at submission. |
| Sorting | #105, partial | Lowest rating appears alongside highest rating and reliability. Hotspots without ratings appear last in both rating orders. |

The two focused tests for #90 and #109 failed on the preceding code and passed after the fixes. All 310 Django tests passed on isolated MySQL 8.4 with manifest static files. Black, Flake8, Django system checks and the migration consistency check passed. At a 375-pixel Chrome viewport both navigation links and the guest Follow action were visible and clickable. Chrome also showed the retired hotspot as plain text on the discussion list and detail page.

At the time of this second batch, five reports still needed follow-up. #95 needs login throttling shared across workers. #96 requires reconciling registration privacy with immediate sign-in and the existing duplicate-account feedback. #97 requires HTTPS provisioning on AWS. #104 needs a decision about retaining other people's replies when a forum author deletes their content. For #105, the address prefill report needs the screen and steps. The existing review story allows one editable review per author per hotspot.

### November 23, 2026 — Final-presentation features (replies and votes, settings and dark mode, profiles, Near me)

- Branched from `develop` `9749dfb` (after PR #110). Branches are stacked in merge order: `linj-review-replies`, `linj-user-settings`, `linj-user-profiles`, `linj-near-me`.
- Replies and votes: `ReviewVote.value` (+1/−1, existing votes stay upvotes) and `ReviewReply` (`reviews/0004`); `REVIEW_REPLY` registered in `moderation/registry.py` with `automod.reply_hold_reasons`; `Notification.Kind.REVIEW_REPLY` and the `review_replies` preference (`notifications/0003`). Removing a review removes its replies, and the confirmation page says so.
- Settings: `accounts.UserSettings.theme` (`accounts/0002`) and the `flag_outcomes` preference (`notifications/0004`). The dark stylesheet `theme-dark.css` is generated from `site.css` by `scripts/build_dark_theme.py`; rerun it after changing colours.
- Profiles: `accounts/profiles.py` counts only public content; star-only ratings remain anonymous (#100) and are counted only on the owner's view.
- Near me: `sort=nearest&near=<lat>,<lng>` on the map and API (rounded to 4 decimals, about 10 m); not a filter, so counts and chips are unchanged.
- Verified on MariaDB 10.11 with `collectstatic` and the CI-style settings (`DJANGO_DEBUG=0`, `DEMO_MODE=0`): all **301 tests passed on develop before the work** and **350 pass on `linj-near-me`** (49 new). Each branch also passes its full suite on its own (323, 332, 340). Black, Flake8, `manage.py check`, `makemigrations --check` and `git diff --check` pass. Not yet run on MySQL 8.4 or Travis.
- Browser checks (headless Chrome, demo data, 62 scripted checks with real clicks, no JavaScript errors): voting up/down/switch/remove; posting, blocked, empty and held replies; flagging a reply through the form; deleting a reply; visitor view and "Log in to reply" return; reply notice opening the reply; Settings opt-out stopping reply notices; the header theme switch; administrator approve/remove from the queue and the resulting author and flagger notices; profile links and 404; Near me from the button and the Sort menu, with filters, "Stop using my location", denied permission and the API. Dark mode was reviewed on every main page, including the forum, Inbox and administrator pages. No horizontal scrolling at 390 px. The header fits from 1024 px up for contributors and administrators. It still overflows at 761–1023 px, as it already did on develop, but by less than before.

### November 23, 2026 — First testing-party fixes for integration

- [#98](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/98) and [#94](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/94) cover hotspot discovery. In Chrome, choosing Picnic Area on a shared marker also selected the Picnic Area profile. Searching City Tech returned the same two records as its provider filter in the local sample.
- [#100](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/100) applies posting limits to star-only ratings and makes published ratings reportable. A held rating stays out of the public average and map API. Rating-only entries omit the rater's name in the public profile and flag form.
- [#107](https://github.com/gcivil-nyu-org/team2-mon-fall26/issues/107) limits automatic sample loading to an empty catalog. A local web-container restart preserved a staff correction and the newer source date. Explicit imports still update official fields.
- Five regression checks failed on the previous code. All 301 Django tests passed on isolated MySQL 8.4 after the fixes, alongside Black, Flake8, Django system checks and the migration consistency check.
- The integration branch is `develop`. Its GitHub rules require one independent approval before merge. The next acceptance step is to check the deployed integration build against these four reports.

### November 16, 2026 — PR #85 static-asset test repair

- Reproduced the single failing map-clustering test from Travis builds #71 and #72 against isolated MySQL 8.4 after `collectstatic`, with the pinned project dependencies and production manifest storage.
- Replaced hard-coded static filenames with Django's resolved static URLs. Retained the script-order, stylesheet-presence and profile-exclusion checks; no application, database or CI configuration changes.
- The two targeted map/profile tests pass with both production hashed URLs and development URLs. All **294 tests pass on isolated MySQL 8.4** with production manifest storage; Black, Flake8, Django system checks, migration consistency and `collectstatic` pass. Coverage is **98%** across the existing `--source=.` scope, including tests and migrations.
- Merge and remote CI/deployment remain follow-up steps. Preserve the existing main approval rule and synchronize the repair back to develop after merging.

### November 15, 2026 — E05 moderation for E08 discussion posts and comments

- Synchronized branches locally: `develop` was one PR ahead of `main` (#82 map pin clustering) and `main` had one merge commit not in `develop` (#78, no file changes). Merged `origin/main` into `develop` (`8d0715d`, tree identical to `origin/develop`) and fast-forwarded local `main` to it. Pushing both is still required.
- Branched `linj-E05-forum-moderation` from the synchronized develop. Registered `ForumPost` and `ForumComment` (replies are comments) as flaggable types, so the existing flag form, Held/Flagged queues, approve/remove/dismiss, bulk actions, moderation log, author-deletion flag withdrawal and community auto-hide all apply to them. Added `is_held` to both (`forum/0002`).
- Automated checks: forum forms block links/emails/phone numbers/blocked terms (title and body); `automod.forum_hold_reasons` applies the review hold rules (promotional wording, profanity, duplicates, capitals, repetition, posting speed, repeat offenders) with forum trust. Review rules and wording are unchanged. New setting `MODERATION_COMMENT_BURST_LIMIT` (10).
- Forum views: held posts/comments are visible only to their author (badge and note); held posts take no comments or votes; held comments can't be replied to or voted on, and keep a placeholder only when they have public replies. Comment counts exclude held comments. Flag links on other users' posts and comments.
- Notifications: the existing moderation notices now cover forum content with matching wording (`Notification.content_label`/`subject`, `notifications/0002`); held discussion posts are announced to followers only on approval, once (`DiscussionAnnouncement`). Removal pages warn how many comments/replies go with a post/comment. Added a **Recent discussions** admin tab.
- Verified with Django's SQLite backend: all 294 tests pass (268 existing, 26 new in `moderation/test_forum.py`); Black, Flake8 and `makemigrations --check` pass. Not yet run on MySQL or CI; no manual browser check; not pushed, merged or deployed.

### November 8, 2026 — PR #78 notification concurrency review

- Reviewed the 28-file develop-to-main notification change, including event hooks, recipient ownership, preferences, moderation visibility, migration and UI links. Both Travis checks passed for original head `142e66a`; all original 264 tests also passed locally on MySQL 8.4.
- Reproduced two failures with independent MySQL connections: simultaneous reviews created two unread summaries instead of one; simultaneous reports generated two outage alerts for one state change. Added transaction and row locks for summary creation/update and alert transitions, plus two regression tests that fail before the fix and pass afterward.
- Verified the fixed code with all 266 MySQL tests, Black, Flake8, `manage.py check`, and `makemigrations --check --dry-run`. No migration or notification-policy change is required.
- Branch rules require a PR and one independent approval for develop. The fix is awaiting that approval; PR #78 and production acceptance remain pending. Reconciled US25/US26 progress against their existing accepted/closed GitHub records.

### November 7, 2026 — US27 follow-up: summaries and availability alerts

- After review, followers no longer get one notification per rating/review. Reviews are folded into one unread summary per hotspot ("3 new ratings and reviews on …"), like availability reports; `ReviewAnnouncement` ensures each review is counted once.
- Added availability alerts: a hotspot "may be down" when at least 3 different people's latest reports in the last 24 hours say Unavailable, or its E06 reliability score is below 50%; it is "working again" at 70% with no burst. Alerts are sent only on these state changes (`AvailabilityAlertState`) and have their own preference. Thresholds are settings (`AVAILABILITY_ALERT_*`). Rationale and sources are in E07-NOTIFICATIONS.md.
- The unmerged `notifications/0001` migration was regenerated. Verified with SQLite: all 264 tests pass (41 in `notifications`, 99% coverage of the app); Black, Flake8 and `makemigrations --check` pass. Not yet run on MySQL or CI.

### November 7, 2026 — E07 US27 in-app notifications

- Branched `linj-E07-US27-notifications` from develop `034e762`. Added the `notifications` app: `Notification` (recipient, kind, optional hotspot and generic target, text snapshots, batch count, read time) and `NotificationPreference` (three followed-hotspot opt-outs, default on), migration `notifications/0001`.
- Triggers are explicit calls after each change is saved: E03 review creation (`reviews/views.py`), E06 availability reports, E08 topic creation with a hotspot, E04 retirement (only on an active → retired change), and the shared E05 services (`hold`, `auto_hide_if_widely_flagged`, `approve`, `dismiss_flags`, `remove_content`). Followers never hear about their own actions; retired hotspots and demo reviews produce nothing.
- Added the Inbox, open/redirect, mark-all-read (POST) and preference views, the header "Inbox" link with unread badge (context processor), and styles. The signed-in mobile header previously overflowed at 390px width (510px page); it now moves the navigation to its own scrollable row and the page fits (390px) on the map, profile, followed and Inbox pages.
- Verified locally with Django's SQLite backend (MySQL client not available in this environment): all 258 tests pass (223 existing, 35 new in `notifications/tests.py`, 99% coverage of the app); Black, Flake8, `manage.py check` and `makemigrations --check` pass. Headless-Chrome checks at 1280px and 390px covered the Inbox, preferences, opening a notification and the mobile header. Not yet run against MySQL or in CI, not merged or deployed.

### November 2, 2026 — PR #67 promotion review and E06 login-return fix

- Reviewed develop head `1059966`, whose tree matches the previously reviewed PR #66 revision. E05/E06 and CI changes are promoted alongside the existing E07/E08 work; migrations add availability/moderation storage and the review hold flag without deleting user data.
- Two new MySQL regression tests reproduced the incorrect login destination for expired-session Working/Unavailable submissions. Replaced the endpoint-based redirect with a return to the active hotspot profile's availability section, retaining the shared active-contributor role check and POST-only writes.
- All 223 tests passed on isolated MySQL 8.4 in 37.683 seconds, including actual sign-in, successful profile return, no automatic report creation and an explicit retry for both statuses. Black checked 92 files; Flake8, Django system checks, migration consistency and diff checks passed.
- Latest-head CI, merge and deployment/production acceptance must be verified separately. No new Story closure or production database modification is claimed by the local validation.

### October 30, 2026 — E06 availability reports, reliability score and sorting (US22, US23, US24)

- Added the `availability` app: `AvailabilityReport` (hotspot, reporter, Working/Unavailable, timestamp) with migration `0001`, a POST-only `contributor_required` report view, and an "Availability reports" section on the hotspot profile. Reports are stored separately from `reviews.Review`, so ratings and averages are unchanged.
- Proposed reliability rules, kept as constants in `availability/services.py` for the team to adjust: a report counts for 30 days; each person's newest report per hotspot is the only one counted; the score is the share of those reports that say Working; no score is shown until 3 different people have reported ("Not enough reports yet"). The profile labels reports as community observations, not a guarantee of live connectivity, and shows each report's source and date.
- Added a "Sort by" control to the map page and `sort=rating|reliability` to the JSON API. Hotspots without a rating or enough reports come after those with data, ties keep the default order, and sorting combines with the existing filters. Sorting is not counted as a filter. The API records now include `reliability_score` and `availability_report_count`.
- Open decisions for the team: conflicting-report handling beyond "newest per person", seating/accessibility tags (not started), and whether reports need a cooldown against repeat submissions.
- Verified: 112 tests passed before merging `develop` (92 existing and 20 new in `availability/tests.py`), and all 204 pass after merging the E05 and E07 work from `develop` (Nov 1), with Django's SQLite backend, `makemigrations --check`, and a manual browser check of the profile section and the reliability sort against the 36-hotspot sample. Not yet run against MySQL or in CI, not yet deployed.

### November 1, 2026 — E05 content flags and moderation (US19, US20, US21)

- Branched `jiahao-E05-US19-21` from `develop` and merged `main` to bring E04 (PR #54) into the E07 line. The only conflict was `hotspots/urls.py`, resolved by keeping both the E07 follow routes and the E04 `/manage/hotspots/` routes. E07 follow views already exclude retired hotspots.
- Added the `moderation` app: `ContentFlag` (generic reference to the flagged item, unique per user per item, status open/removed/dismissed/withdrawn) and `ModerationRecord` (append-only log with a content snapshot), migration `moderation/0001`. A registry of flaggable types keeps one workflow for E03 reviews and future E08 content.
- Added the flag form, administrator moderation view (flagged / recent / log), removal confirmation with required reason, flag dismissal, an Administration-page panel, Flag links on the hotspot profile, and Django admin registrations (log is read-only).
- Design decision: removal deletes the review (as author deletion does) and keeps a snapshot in the log rather than soft-hiding it, so no existing review query changes. The author can post a new review afterwards.
- Added 26 tests in `moderation/tests.py`. The full **149-test suite passed** locally on MariaDB 10.11 with both `DEMO_MODE=1` and the CI settings (`DEMO_MODE=0`, `DJANGO_DEBUG=0`); Django system and migration consistency checks passed. CI on MySQL 8.4 has not run yet.
- Browser checks (Chromium): visitors see no Flag link; contributor flag with empty-reason error, success message and "Flagged for review" state; administrator panel counts, flagged view, recent view, removal confirmation and log; review gone from the public profile with the average updated; contributor gets 403 on `/manage/moderation/`.
- Added automated moderation the same day, before the branch was pushed (beyond the #29–#31 acceptance criteria, so the team may want a separate story or a note on E05): `moderation/automod.py` blocks links/emails/phone numbers and configured terms at submit; holds promotional wording, profanity, duplicates, ALL-CAPS, repetition, fast posting and repeat offenders; lets trusted authors skip the soft rules; and auto-hides a review after 3 distinct user flags. Held reviews (`Review.is_held`, migration `reviews/0003`) are excluded from public pages, the map API and averages via `visible_reviews()`; authors see an "Awaiting moderator approval" badge. Administrators get a default **Held for review** tab with per-item Approve/Remove and bulk approve/remove; approvals are logged. The unpushed `moderation/0001` migration was regenerated (automated flags have no user; the log records the author).
- Re-verified: **171 tests pass** (22 new in `moderation/test_automod.py`) locally on MariaDB 10.11 with `DEMO_MODE=1` and with the CI settings; migration consistency checks passed. Browser checks: blocked link error with nothing saved, held message and author badge, held review absent from the public page and average, held tab with automated reasons, bulk remove of two items, single approve, and the phone-width layout of the bulk toolbar.
- PR #60 review (Boqing, changes requested) fixes: (1) author edits now lock the review row and save only rating/text (`update_fields`), so a hold made during the edit is kept and a review removed during the edit is not recreated; moderator removals, dismissals and approvals lock the same row. Approvals also carry the version the administrator viewed and refuse to publish text edited after that. (2) Bulk removal is now two steps: the queue button opens a confirmation page listing the selected items and nothing is deleted until it is confirmed with a reason. (3) The policy and extended acceptance criteria are documented in `docs/E05-MODERATION-POLICY.md`, pending team agreement. Added `moderation/test_review_fixes.py` (13 tests), including deterministic interleavings that fail against the previous code. **184 tests pass** locally on MariaDB 10.11.
- Noted, not changed: on a 390 px viewport the signed-in header is wider than the screen because of the E07 "My followed hotspots" link.

### November 2, 2026 — E08 discussion forum MVP (US28–US30)

- Added the separate `forum` app with public discussion listing/detail, question/discussion topics, optional active-hotspot references, threaded comments/replies, and unique per-user helpful upvotes on posts and comments.
- Contributor-only create/reply/vote actions use E02 access controls. Forum votes never modify E03 reviews or hotspot rating aggregates. The navigation links to Discussions.
- Added automated tests for public reading, contributor-only writes, threaded replies, vote add/remove/uniqueness, and review-rating isolation. All **136 tests** pass against the Docker Compose MySQL database; Django system checks and `makemigrations --check --dry-run` pass. Production deployment, manual browser acceptance and GitHub workflow state were not checked. E05 content reporting/moderation remains out of scope.

### October 24, 2026 — E03 rate, edit, delete and upvote reviews (US11, US13, US14, US15)

- Added `reviews` forms, views and URLs, templates (`review_form.html`, `review_confirm_delete.html`), the `ReviewVote` model, and migration `0002` (unique review per author per hotspot; unique vote per user per review). All views use `contributor_required`.
- The profile's contribution panel now shows the rating form entry point, or the user's own rating with Edit/Delete; written reviews show an upvote control and count.
- Updated one existing hotspot test that created several reviews by the same author for one hotspot, which the new constraint forbids.
- Added tests for each acceptance criterion in `reviews/tests.py`. Verified: all 90 tests pass against the Docker Compose MySQL database (`scripts/test.sh`). Not yet checked manually in a browser.


### October 20, 2026 — E02 account registration and access (US06–US10)

- Added the `accounts` app. `roles.py` defines visitor/contributor/administrator on Django's user model and groups (no custom user model, so existing review data is unaffected). Migration `accounts/0001_role_groups` creates the `Contributors` and `Administrators` groups.
- Added shared access checks in `accounts/permissions.py` (`contributor_required`, `administrator_required` and matching class-based mixins) and a `roles` context processor (`user_role`, `user_is_administrator`).
- Added sign-up, login (generic error) and POST-only logout views and templates, safe `?next=` handling, flash messages, header account navigation, the `/manage/` administrator area, a project 403 page, and the `set_administrator` management command.
- Added the US09 "Rate this hotspot" prompt to hotspot profiles (`hotspots/templates/hotspots/_contribute.html`) for E03 to extend.
- Settings: `LOGIN_URL`, `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL`; optional `DJANGO_CSRF_TRUSTED_ORIGINS` and `DJANGO_BEHIND_HTTPS_PROXY` for HTTPS deployment (documented in `.env.example` and README).
- Added 33 tests in `accounts/tests.py`, mapped to each story's acceptance criteria (stand-in contributor/administrator views test access rules ahead of E03/E04).
- Verified: all 72 tests, `manage.py check` and `makemigrations --check` pass against a local MySQL-compatible server (MariaDB 10.11), not yet in the Compose MySQL 8.4 container. Checked sign-up, login (including a wrong password), return to `#contribute`, the 403 for contributors on `/manage/`, logout, and the admin area in a headless browser at 1280, 375 and 320 px widths, with no horizontal scroll.
- Branch: `jiahao-E02-US06-10`.

### October 18, 2026 — E01 search and filters (US02–US05) and US12 checks

- Added `hotspots/filters.py`, shared by the map page and `/api/hotspots/`: `q` location search and `borough`, `neighborhood`, `provider` and `type` (official access type) filters, combined with AND. Blank values remove a filter; inactive records are never returned.
- Added the search/filter form above the map with removable filter chips, "Clear all", an "X of Y hotspots match" count, and a "No hotspots match your search" state separate from the empty-dataset state. Dropdowns apply on change with JavaScript and through the Search button without it. The API echoes the applied filters.
- Added 15 search/filter tests (expected hotspot IDs on page and API, select/change/remove, combined filters, no-match) and the US12 average-rating sequence test.
- Verified locally: all 39 tests, `manage.py check`, and `makemigrations --check` pass on SQLite. Checked the page against the 36-record sample in a desktop and a mobile browser. All 39 tests then passed against the Docker Compose MySQL database (`docker compose exec web python manage.py test`).
- Added optional `compose.dev.yaml` for live-reload development (documented in README).
- Branch: `jiahao-E01-US02-05`.

### October 16, 2026 — E01 foundation and first working demo

- Added Python/Django/MySQL project setup, migrations, Gunicorn/WhiteNoise, generated local environment settings, and Docker Compose startup with database/web readiness checks.
- Implemented US01, US31, and US18 behavior, including map selection, shared-coordinate record selection, public profiles, existing review display, source labels, and empty states.
- Integrated the team's official sample with stable `doitt_id` upserts and preserved review relationships. Added clearly labeled optional demo ratings/reviews that are hidden outside demo mode.
- Verified 21 tests against MySQL, Django system checks, and migration consistency. Verified desktop/mobile pages and fresh startup from a separate empty MySQL volume, including import and demo seeding.
- Initial implementation commit: `c0c309e`; initial draft: [PR #46](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/46).

### October 16, 2026 — Naming, project documentation, and handoff

- Renamed the profile's review section from “Community experience” to “Hotspot Reviews” while retaining its community-source label.
- Expanded README with the project description, implemented scope, and links to this progress record and agents.md. Corrected the average-rating dependency to US12 / #22.
- Created this Epic/Story progress baseline from current GitHub issues and implemented code. Added next steps and archival instructions.
- Created `boqing-E01-US01/31/18` from the implementation branch and pulled the latest main; no incoming changes or conflicts were found.
- Rebuilt the updated demo and reran all 21 MySQL tests, Django system checks, and migration consistency checks successfully before publication.
- Published the consolidated implementation and documentation in [PR #47](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/47), superseding the earlier draft #46.

### October 26, 2026 — PR #53 review and migration safeguard

- Reviewed E03 against US11, US13, US14 and US15, including authentication, ownership, CSRF, rating aggregates and helpful-vote isolation.
- Added a duplicate-review preflight before any MySQL DDL in migration 0002. Legacy duplicate hotspot/author pairs now stop with an actionable error; the migration never chooses or deletes user content automatically.
- Added two migration regression tests: unchanged unique/demo records upgrade successfully; duplicate records leave data/schema untouched and can be retried after an explicit data decision.
- Verified all 92 tests against a separate MySQL 8.4 Compose project, plus `manage.py check`, `makemigrations --check --dry-run`, and `git diff --check`.
- Verified the browser flows listed in the current milestone on the isolated localhost:8001 instance. Deletion was confirmed by automated tests; the browser check exercised confirmation and cancellation.
- Reconciled stale E01/E02 progress text with merged PRs and closed E01 issues. This records local review results, not new production acceptance or Story closure.

### October 26, 2026 — E04 administrator data maintenance (US16–US17)

- Assigned E04 and US16/US17 to Boqing and recorded the manual-refresh/non-destructive-retirement policy on the Epic and US17. US18 remains previously implemented and closed.
- Extracted the validated atomic CSV importer for web/CLI reuse; added administrator upload/list/search/status-filter/pagination, official-field editing and confirmed retirement.
- Retired records stay out of discovery, profiles and contribution actions. Existing reviews and helpful votes remain stored. Reimport does not reactivate records; field-limited edits cannot undo concurrent retirement or change source identity/acquisition date.
- Added 22 regression tests. The full **114-test suite passed on isolated MySQL 8.4**, plus Django system checks, migration consistency checks and diff whitespace validation. No schema migration is required.
- Browser checks verified visitor login/return, stored-record search, editing reflected on the public profile, cancellation and confirmed retirement, and the Retired filter. CLI reimport and database/public-route checks verified the retired record retained four local review fixtures and one helpful vote without returning to public discovery. CSV upload validation/idempotence/rollback were tested through Django's HTTP test client.
- Updated README and this progress archive. [PR #54](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/54) contains the implementation and author self-review. A normal merge attempt was blocked by the required external approval; automatic merge is disabled. No branch protections were changed. Deployment and production acceptance remain with the team; Docker is local validation only.


### November 2, 2026 — PR #63 CI quality and coverage review

- Added Black, Flake8 and coverage collection to the existing Docker/MySQL Travis workflow. The formatting changes preserve the AST of all changed production Python files and migrations; the only other Python change removes an unused test import.
- Review found that Coveralls was reading the default `/app/.coverage` instead of the generated `/tmp/.coverage`, and the application image contains neither Git nor `.git`. The upload command now points to the measured data and supplies Git metadata from the CI checkout through Coveralls' supported environment fallback. PR builds receive their PR number; normal branch builds omit the `false` sentinel in the uploader only, preserving the original Travis variable for deployment decisions.
- The reviewed code passed all **204 tests on isolated MySQL 8.4** (37.577 seconds), Black (83 files unchanged), Flake8, Django system checks and migration consistency checks. Coverage reported **99% across the configured `--source=.` scope**, which includes tests and migrations; this is not an application-only metric.
- Offline Coveralls payload checks against that actual coverage file produced **81 source files and 3,272 covered lines**, the exact tested head `368f549339c94cb1b41b80b6e99fc5caf1df2373`, and the expected PR association. A separate branch-build check correctly omitted the PR field. No payload was uploaded to Coveralls during local verification.
- Review fixes affect CI reporting only. PR merge, remote CI/Coveralls delivery, integration deployment and production acceptance remain separate steps and are not asserted by this validation record.

### November 2, 2026 — E07 production PR review and login fix

- Reviewed PR #62 at its original E07 head `4205bdc`. Synchronized main `6510446` into the branch and resolved `hotspots/urls.py` by retaining both E04 management and E07 follow/list routes. No E05/E06 code was included.
- Fixed the previously reproduced expired-session follow/unfollow HTTP 405: sign-in returns to the GET-safe hotspot profile for an explicit retry. Mutations remain POST-only, user-scoped and CSRF-protected.
- Added regression tests for follow and unfollow through actual login/return/retry, and GET mutation rejection. All **126 tests passed on isolated MySQL 8.4**, including existing E04 coverage. Django system checks, migration consistency and diff checks passed.
- Independent review found no additional blocking authorization, data or migration issue. The additive migration creates only HotspotFollow with a unique user/hotspot pair; existing rows are not rewritten.
- PR #62 targets main; existing Travis configuration can deploy production after a successful main build. This entry records local validation before merge, not CI success or completed production deployment/acceptance. US27 notifications remain future work. The login fix should also be synchronized back to develop.


### November 2, 2026 — PR #64 forum review fixes

- Reviewed the forum against US28–US30 and reproduced three defects before fixing them: discussion-list helpful counts multiplied by comment count; a malformed reply parent ID raised HTTP 500; and a 300-level reply chain raised RecursionError while rendering the thread.
- Count distinct forum votes across comment joins and validate reply IDs before querying. Render the existing nested comment markup using an iterative traversal, preserving sibling order and arbitrary reply nesting without recursive template calls.
- Added four regression tests covering combined comment/vote counts, invalid parent input, deep thread rendering and parent/sibling ordering. All **140 tests passed on isolated MySQL 8.4** (15.587 seconds); Django system checks, migration consistency checks and whitespace validation passed. No schema change is required for these fixes.
- This records local review validation before merge. CI success, deployment completion and production acceptance are not asserted; E05 reporting/moderation remains separate.

### November 2, 2026 — Week 7 presentation and delivery reconciliation

- Reconciled merged PRs #63–#71 with main/develop, the current milestone and production read-only observations. Main build 279108564 passed 223 tests. No new application tests or production writes were performed for this documentation update.
- Added branch-labeled CI/coverage badges and corrected stale README statements that CI, availability and reliability were unimplemented. Public badge responses were checked: main CI passing, develop coverage 98%, main coverage unknown.
- Updated the Wiki and milestone to the required eight-part presentation sequence, preserving the original E05 goal and recording E06/E07/E08/CI as additional work. Kept the original forecast unrecorded and distinguished 11 closed points from 6/8 closed milestone Stories.
- Created the cumulative retrospective report with separate Week 4–7 tabs, preserving earlier published retrospective matrices. Added implementation/acceptance notes to open E07/E08 Stories and moved implemented E08 Stories to Review/QA without closing or estimating them.

### November 23, 2026 — Login cooldown, forum authorship and HTTPS

- **#95.** The public and admin login forms share an expiring MySQL counter for each username. A fifth failure returns HTTP 429 with a 120-second retry deadline. Attempts during the cooldown leave the deadline unchanged. A successful sign-in clears the counter, and partial counts expire after 24 hours without a failure. Chrome showed 120 seconds initially, 60 seconds halfway through and an enabled button at expiry. Refreshing the login page preserved the countdown.
- **#104.** The author can edit or delete a discussion or comment. Removing a discussion preserves the replies in a closed thread and withdraws flags on the removed text. Removing a comment moves its direct replies to its parent. A moderator must review the current version of edited, held content before publishing it.
- **#96.** The team retained US06's explicit duplicate-field feedback and immediate sign-in, accepted the account-existence disclosure and closed the report as not planned.
- **#97.** The application can enforce HTTPS, set Secure cookies and send HSTS behind a trusted TLS endpoint. The integration HTTPS probe timed out and the local AWS session had expired. Verify the integration and production listeners and certificates, enable the settings on a working TLS endpoint, then check the live redirects, cookies and HSTS after the team's deployment handoff.

All 318 Django tests passed on MySQL 8.4 with manifest-based static assets. Coverage reported 99%. The suite includes concurrent updates to the login counter, review of edited comments, preservation of replies, and redirects and cookies under the HTTPS configuration. Black, Flake8, Django system checks, and the migration consistency check passed. Both new migrations applied to a local database with existing data.

### November 23, 2026 — PR #113 review

Three regression tests failed on Lin's original revision and passed after the review corrections. Public badges now count eligible written reviews at active hotspots. The author's delete confirmation explains that replies are also removed and counts only replies the author may see. Opening a reply notification returns to the Inbox if its parent review became a star-only rating. Settings writes are atomic, and votes and replies use the current review under a database lock. After a session expires, signing back in returns a contributor to the hotspot to retry.

The distance query carries rounded coordinates in the results URL, which can appear in browser history and server access logs. Verify browser location on an HTTPS deployment before using it in the live presentation.

The updated suite passed all 354 tests on MySQL 8.4 with `DEMO_MODE=0`, `DJANGO_DEBUG=0` and manifest static files. Coverage reported 98% for the repository's configured measurement. Black, Flake8, the Django system check and the migration consistency check passed.


### December 8, 2026 — Explore nearby places (E01 extension)

- Added the independent `places` model, migration, idempotent snapshot importer and public `/api/hotspots/<id>/places/` endpoint. Queries combine indexed geographic bounds with exact distance filtering, validate categories and the 500/1000/2000 m radii, and cap results at the nearest 100.
- Imported 4,082 real OpenStreetMap objects acquired on December 7, with query, checksum, attribution and coverage documentation. First startup seeds an empty catalog; `--if-empty` preserves it on restart. No per-user Overpass requests or new paid service are required.
- Added Explore nearby to map previews and hotspot profiles. The English UI includes category/radius controls, linked map markers and cards, source dates, optional venue information, source/website links and walking-directions links from the hotspot. It distinguishes venue proximity, Wi-Fi coverage, listed hours and scheduled exhibitions.
- All **401 Django tests passed on MySQL 8.4** with `DJANGO_DEBUG=0`, including 21 new POI tests. Black, Flake8, JavaScript syntax, Django system checks, migration consistency and whitespace checks passed. The real snapshot imported successfully, and initialization correctly skipped an existing catalog. A deliberate refresh aligned stored acquisition times with the final snapshot metadata.
- An isolated DOM harness checked lazy loading, category/radius queries, stale-response suppression, selection, external-text/URL safety, tile-failure fallback, retry and empty states. Chrome verified map-preview navigation to the selected hotspot, category/radius changes, card-to-marker and marker-to-card selection, and a 390 px mobile layout. Bryant Park returned 73 places within 500 m, including 3 bookstores and 3 library records; 1 km included 6 bookstores and 10 gallery/museum venues.
- Local demo: `http://localhost:8010/hotspots/1344/#explore-nearby`, isolated Compose project `connectnyc-poi`. Branch `boqing-nearby-poi` contains the implementation; PR/CI, integration/production deployment and workflow updates remain separate release steps.


### December 8, 2026 — Larger nearby-place search radii

- Added 5 km and 10 km choices alongside 500 m, 1 km and 2 km. Updated API validation, empty-result map zoom defaults, UI and setup documentation. The nearest-100 cap and full matching count remain visible for broad searches.
- All 22 POI tests passed on isolated MySQL, including a new regression for the exact 5 km and 10 km boundaries with category filtering. Black, Flake8, JavaScript syntax and whitespace checks passed. The local demo was rebuilt; the profile renders both new options and live API checks returned 1,763 matches at 5 km and 2,949 at 10 km around Bryant Park, each showing the nearest 100.
- Stored in local branch `boqing-nearby-poi`. No additional service concepts were implemented, and no production or GitHub/ZenHub workflow state changed.


### December 8, 2026 — Independent Agent page and DeepSeek integration

- Added `/agent/` with an English chat, live Leaflet map and linked hotspot/POI cards. Source metadata and hotspot-to-venue relationships remain visible. Existing profile pages can open the Agent with the hotspot selected.
- Added four bounded read-only Django tools and a CSRF-protected SSE gateway. The optional private Node service uses pinned Pi Agent Core 1.8.0 and DeepSeek, with eight-tool/60-second limits, bounded retries, cancellation and explicit Search mode fallback. Search origins/IDs come from actual data. Multi-category results retain their associations and deduplicate shared venues.
- All **426 Django tests** passed on MySQL, including 24 new gateway/data tests. All **21 Node tests** passed. Black, Flake8, JavaScript syntax, Django checks, migration consistency and whitespace checks passed. No database migration was needed for the Agent.
- Browser/fixture checks covered live map updates, card selection, error/empty states, stop/retry, split UTF-8/SSE, safe text and links, IME entry, history size, scroll/selection preservation, reduced motion, dark styling and a narrow viewport. Real local searches verified Bryant Park cafes, Union Square Park libraries, empty catalog matches, zero-radius rejection and grouped 5,000-meter input. The arts example explicitly uses a 2 km radius because the local catalog has no hotspot within 500 m of the Metropolitan Museum of Art.
- A real DeepSeek request successfully resolved Bryant Park, searched hotspots, read details and found six bookstores; its map arrived before the completed English answer. A browser request for cafes and bookstores completed in AI mode with 18 venue markers. The supplied key is saved only in the ignored local `.env` (0600), never in tracked files.
- Local demo remains `http://localhost:8010/agent/`, branch `boqing-city-agent`. Optional Compose deployment includes the internal web hostname and threaded Django workers to support Agent-to-Django requests while a stream is open. This is not an AWS deployment.
- Published the preceding **POI-only** commits as [PR #116](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/116) to `develop`. Teammate approval and CI are pending; the Agent changes are separate and remain local. No Story points or ZenHub states were changed.

### December 8, 2026 — POI integration merge and production promotion

- Confirmed linj4114's approval and successful Travis branch/PR builds for POI head `e25df83`, then merged #116 into `develop` at `2d0b432`. A read-only deployment review confirmed migrations, static collection and the idempotent 4,082-object POI import run before Gunicorn in the Docker entrypoint.
- Opened [PR #117](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/117), `develop` to `main`. Its scope includes POI and the previously approved #111/#112 fixes; it excludes the local Agent and proposed geocoding search. GitHub reports it as mergeable with no conflicts, but blocked by the required independent approval. The repository's active protection rules require one approval on both branches and do not permit the current account to bypass them.
- At this handoff the develop build and release PR build are queued. Main remains `0d80980`; no production merge or deployed acceptance is claimed. Next: obtain the release approval, confirm CI, merge, then verify the live nearby-place UI/API and imported catalog. Earlier archive entries retain the workflow state observed at their respective times.

### December 8, 2026 — Shared place search and deployable Agent

- Added ordinary map search modes for nearby places and catalog keywords. Submitted place names resolve through the local catalog or an explicitly enabled Nominatim-compatible provider. Shared MySQL storage caches positive/empty results and throttles provider calls across workers; bounded requests, NYC bounds and verified candidate IDs prevent guessed locations or unlimited retries. Ambiguous/broad locations require clarification.
- Added coordinate indexes and one bounded candidate-distance pass. Auto search checks 500 m, 1 km, 2 km and 5 km for at least five matches. Explicit radii through 10 km stay hard limits. Existing keyword/near-me links and official filters retain their behavior. The map shows the origin, radius, distances and actual expansion.
- Packaged the pinned Node runtime and Django in one Docker image. With AGENT_ENABLED=1, the supervisor starts loopback-only authenticated Node and threaded Gunicorn, forwards shutdown and fails the container if either process stops. Deployment remains an explicit opt-in with protected model credentials. The Agent reuses the shared resolver/search services, preserves explicit user radii and retains current distances while adding hotspot details.
- All **463 Django tests passed on isolated MySQL**; coverage was **99%**. All **34 Node tests passed inside the final image**. Black, Flake8, Django checks, migration consistency, JavaScript/shell syntax and whitespace checks passed. Provider calls in automated tests are mocked.
- Live local browser checks resolved Empire State Building, returned nine sample hotspots after expansion to 5 km, retained zero results at an explicit 500 m, and preserved the two City Tech keyword matches. Real DeepSeek produced hotspot/bookstore map results; a separate 1 km request returned Bryant Park at 628 m and retained its distance after details enrichment. No browser console errors were observed.
- Replaced moving-head production PR #117 with fixed POI release [#118](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/118) at `release/nearby-poi` / `2d0b432`. This keeps the new Agent/search increment targeted to develop. No production activation, Story point changes or ZenHub closure is claimed. The default AWS login needs refreshing before integration settings and deployed acceptance can be checked.

- Published the Agent/shared-search increment as [PR #119](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/119), `boqing-city-agent` to `develop`. The implementation head was `b802a1a`; this documentation update records the created PR. Required independent approval and live dev activation remain pending.

### December 8, 2026 — Independent place-search release

- Boqing confirmed integration acceptance of the new place-based Wi-Fi search from develop `f377a6e` and authorized a separate main promotion. Prepared `release/place-search` from main `7448a8b`; Agent pages, model configuration and Node runtime remain on develop.
- The release carries geocoding/cache/throttle services, indexed coordinate queries, adaptive and explicit-radius search, ordinary map/API integration and the related migrations. Existing POI browsing and keyword URLs remain supported.
- Updated README, location-search setup and the E01/US02 progress record. Production uses the `GEOCODING_*` environment settings; no model API key is required.
- The isolated Python-only release passed all 436 Django tests on MySQL 8.4 (92.314 seconds), with 99% coverage (7,732 statements, 111 missed; tests and migrations included). Black, Flake8, Django system and migration consistency checks, JavaScript syntax, whitespace and credential scans passed.
- Smoke checks on the release build resolved Empire State Building and returned nine sample-catalog hotspots within the auto-expanded 5 km radius, with Bryant Park nearest at 628 m. Legacy City Tech keyword search still returned both sample records. The map includes Nearby a place and no Agent link. These counts describe the bundled local sample, not the production catalog.
- PR review/CI, merge and production verification remain pending. The local AWS login has expired, so production `GEOCODING_*` settings could not be confirmed; no production deployment is claimed.

### December 8, 2026 — Approved releases merged

- Verified linj4114 approvals and successful branch/PR Travis checks, then merged POI #118 into main at `7448a8b` and Agent/search #119 into develop at `f377a6e`. The new branch builds were queued at this check; deployed acceptance is not claimed.
- Opened [PR #121](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/121), main to develop, to synchronize the one production-only merge commit. The comparison contains zero changed files; Agent/search remain on develop. This follow-up requires an independent approval.

### December 8, 2026 — Place-search production release completed

- Boqing confirmed integration acceptance and authorized the separate ordinary-search release. [PR #122](https://github.com/gcivil-nyu-org/team2-mon-fall26/pull/122) promoted search-only commit `dc2bb64` to main at `a0d1ff26a43f89288d967847fae3b9a5fffa4f1c`, after linj4114 approved and both branch/PR CI passed. Agent pages and the Node runtime remain on develop.
- The independent release passed 436 tests on isolated MySQL 8.4 with 99% coverage. [Main Travis build #140](https://app.travis-ci.com/github/gcivil-nyu-org/team2-mon-fall26/builds/279337265) also passed 436 tests (418.985 seconds), reported 99% coverage (7,732 statements / 111 missed, including tests and migrations), and completed its configured deployment stage.
- Production verification: health 200; Nearby a place is visible with no Agent navigation; Empire State Building resolves and returns 42 hotspots in 500 m, nearest 105 m; Bryant Park ambiguity requests selection without claiming a completed search; City Tech keyword search retains 11 results; nearby POI retains 73 places around hotspot 1344. This supersedes the earlier production-pending search notes.
- AWS configuration is managed by the teammate; no AWS settings were changed in this release. Keep Agent rollout separate. Main-to-develop synchronization remains a distinct workflow and must retain Agent tests/code when resolving any overlap.

### December 14, 2026 — Agent location confirmation and response flow

- The shared resolver checks street numbers, ZIP codes and boroughs. If several access points share a park name, an exact park result can supply the origin. Ambiguous results offer labeled options. The Agent rechecks the selected ID against the submitted query and preserves the requested radius and venue category.
- One short location cooldown can be retried automatically. Longer cooldowns offer manual retry. A separate preamble and activity log keep tool narration out of the final answer and chat history. The jump control now sits beside the composer controls.
- Local validation passed 468 Django tests on MySQL and 39 Node tests. Black and Flake8 passed. Live local DeepSeek checks returned hotspot and café cards for Bryant Park and the library at 476 Fifth Avenue. A single candidate accepted “Yes”. For five Blue Bottle Coffee locations, a click and a numbered reply both selected the West 40th Street branch and preserved the 500 m radius.
- Next, review the change for `develop` and repeat the two searches against the integration catalog with multiple park access points. This change has no database migration or deployment configuration change.

### December 14, 2026 — Search follow-ups, intersections and library branches

- AI and Search mode use the same radius parser. A numbered choice now keeps the verified location ID, original query and explicit range across follow-ups. Changing venue type preserves the origin. Expanding the radius names the location in the preamble.
- The shared resolver checks both streets against the bundled [NYC Centerline index](LOCATION-SEARCH.md#street-intersections). Ambiguous crossings and library systems prompt a choice. Migration `places.0002` adds operator and local name fields and fills them from matching records in the bundled OpenStreetMap snapshot.
- Local validation passed 471 Django tests on MySQL, 44 Node tests, Black, Flake8, JavaScript syntax and the migration consistency check. Browser checks covered Bryant Park at 500 m and 2 km, the Manhattan and Brooklyn options for Fifth Avenue and 42nd Street, the library at 476 Fifth Avenue and a follow-up for libraries from Blue Bottle Coffee at 54 West 40th Street.
- Next, review for `develop`. Include `data/nyc-intersections.tsv.gz` and the POI snapshot, apply `places.0002` and repeat these checks against the integration catalog. The new migration supersedes the earlier migration-free handoff. No remote deployment or workflow changes were made for these fixes.

### December 14, 2026 — Agent integration candidate

- Based the search fixes on the latest develop merge `3432c39` and kept the additional map API regression test from the place-search release. The web entrypoint runs migrations on startup. The image includes the street index and the POI snapshot used to populate the two new fields.
- After review and a successful develop build, verify the Agent status, Bryant Park, an intersection, library choices and a follow-up with a changed radius on integration. Production promotion is separate.
