# Changelog

## Demo sample business (2026-10)
- The app hosts a made-up sample site at /api/demo-site/mikes-plumbing/ (home, services, hours, faq, contact): plain
  server-rendered HTML with a "Sample business for a hackathon demo - not a real company." banner on every page and no
  phone number. Teach can study it like any website.
- The judge demo account is seeded on startup from PUBLIC_BASE_URL + that path, using the real flow (study → card →
  confirm → practice → driving test, more practice until a real pass). Each step has a timeout and is retried once if
  it stalls. The block list of real businesses stays.
- Generic is_demo flag on a business: outbound, incoming, teaching and practice openers say "<name>, a demo business".

## Nightly practice on hard calls (2026-10)
- Around 2am in the owner's local time (from the area code), with catch-up after a missed night, plus a "Practice on
  my hardest calls" button on Practice and Results. One run per business at a time; a restart releases the lock.
- Picks up to 5 of the worst-graded real calls (outgoing + incoming): fewest steps passed, not booked first, then newest.
  Needs 3+ graded real calls, otherwise "Not enough real calls yet".
- Look-alike pretend customers (same objection, situation and point where the call was lost) are generated from scrubbed
  call text. Names, phone numbers and emails are removed in code and forbidden in the prompt, and the generated customers
  and chats are checked afterwards. They run with the current playbook through the same Practice engine, grader, fact
  check and safety filter. Lessons come out marked "From overnight practice", waiting for keep/undo.
- Results "Overnight" card: practiced N hard calls, booking rate X% (those real calls) → Y% (tonight's look-alikes), time
  of the last run, and its conversations.

## Incoming calls (2026-10)
- Ava answers the shared number. A signed inbound webhook looks up the caller (known customer → greeted by name, last
  call + booking, that business's card + kept lessons; same number at several businesses → the most recent call wins;
  unknown → neutral "AI assistant… recorded" opener, asks which business and matches it by name).
- Signed custom functions: check times, book, move, cancel (same no-double-booking slot index), resend payment link,
  save a new caller ("Called in", not agreed unless they say yes; consent kept with timestamp + their words, removed if
  the words aren't in the transcript), stop → Do Not Call forever.
- Signed call events log incoming calls like outgoing ones (polling, transcript, recording, outcome, summary, 5-step
  grade, learning, Results), with an "Incoming" badge on Go Live and Results.
- "Connect incoming calls" (Go Live) points the shared number at THIS app's PUBLIC_BASE_URL. Tests and test accounts
  are refused. If the webhook can't be reached, the agent's default variables still give the disclosure line and
  take a message.
- Every Retell webhook and function endpoint checks the signature (HMAC-SHA256 of body + timestamp, 5-minute window).

## Judge login, landing copy, fixes 3b + 4 (2026-10)
- Judge / demo login: email + password for the ONE demo owner (from DEMO_OWNER_EMAIL / DEMO_OWNER_PASSWORD), bcrypt
  hash, 5 wrong tries → 15-minute lock. No open signup; Google sign-in unchanged.
- Demo account is not a test account and starts empty. Auto-seeding was removed (no real businesses as demo data).
  A server-side guard refuses any call made under a blocked real-business name or website.
- Landing "How it works": removed the "Coming soon" tags; one plain sentence per step.
- Fix 3b: Claude classifies the business type from the card, and teaching calls skip standard questions and Missing items
  that don't fit. Non-applicable Missing items are also dropped from the card.
- Fix 4: new Contact section. Contact info said on a call (or typed) becomes a Contact fact; phone numbers said digit
  by digit now pass the number check.

## Owner self-test, learning from real calls, Results (2026-10)
- Owner self-test: the owner's "Add me" row is exempt from the 8am–9pm window and the 1-call-per-day rule, but only
  while its phone equals the signup cell (checked server-side). Cap: 10 calls a day, plus a "Call me again" button.
  Consent, the disclosure line and stop → Do Not Call still apply. Everyone else keeps every rule.
- Each finished Go Live call is graded on the same 5 steps as Practice, with "lost at" when not booked. After every
  3 graded calls (and from "Learn from my calls") 1–2 lessons are proposed, each citing real call quotes and recordings.
- One playbook for Practice and real-call lessons, with versions: every keep/undo makes a new version, and the owner
  can go back to any earlier one. Each Go Live call records its playbook version and uses a Retell agent built for
  that version.
- Safety filter now also rejects lessons that skip or weaken the disclosure or soften "stop" (rules + Jev).
- /results: calls, booked, booking rate, money collected, minutes of calling; booking-rate chart (practice → driving
  tests → real calls in groups of 3, with lesson markers); what Ava learned with before/after effect (needs 3+ calls
  each side); recent calls with recording and 5-step result. Results added to the main nav.

## Go Live part 2: Stripe payments + fixes (2026-10)
- Fix A: an hours answer like "only open twenty hours" was marked unclear and parked in Please confirm, then re-parked when
  confirmed. Now any clear hours answer becomes an Hours fact. "8:00" style times pass the number check, and later
  calls reuse existing fact labels so updates replace the old fact ("Updated on call N").
- Fix B: in Practice, an off-card question that isn't booked or stopped always ends as "handed_to_owner".
- Payment amount + label on Go Live (prefilled only when exactly one card price is clearly a deposit or visit fee;
  $0.50 to $5,000). No amount means no link.
- Booked call → Stripe Checkout (one-time, server-side amount, "<business> – <label> – <time>", 24h expiry,
  booking_id in metadata), emailed via Resend. Ava reads the email back and says the payment line. The email is
  taken from the transcript. With no email, the owner sees "No email. Copy link to send it yourself".
- Status: checked every 30s and on page load, plus the webhook. Paid → "Paid $X at <time>" and exactly one
  confirmation email. Money collected today and in total. Small print about Stripe Connect.

## Go Live part 1: calling + booking (2026-10)
- `/golive` screen. The server only unlocks it after a passed driving test, and a card edit locks it again.
- Customer list: CSV upload, pasted rows, "Add me as a test customer", and onboarding contacts. Phones are checked and
  stored in E.164. Each row has a "This person agreed to be contacted" box, unchecked by default. The dialer re-checks it.
- One call at a time from the business number, using a separate sales agent (card facts, kept lessons, note, free slots).
  The opening line is the disclosure. Calls only go out 8am–9pm in the person's local time (timezone from the area
  code, falling back to the owner's), once per person per local day. "Pause all" lets the current call finish.
  Do Not Call is permanent.
- After each call: transcript, recording (saved to Object Storage), outcome and a one-line summary (Claude). A fast
  stop check (Jev) flags Do Not Call. A booking is made only if the slot is still free; a unique index on
  business+slot prevents double-booking. Callbacks are scheduled within the calling rules.
- Live list that refreshes itself, plus Upcoming bookings showing "Payment link: next step" (payments are part 2).

## Phase 4: Practice ("<assistant>'s first day") + Driving test (2026-10)
### Pre-work
- **Repair (approved) for the real account user_2572d91699a5:** call 1's three Please-confirm questions were re-merged with the
  fixed number check. The after-hours fee (+$50) was restored as a Call fact. Support hours stays in Please confirm because the
  owner said "twenty-four" and then "only open twenty hours". Calls are now numbered 1 and 2, and the price/area check and
  3 standard questions are marked covered. It was run once through a temporary localhost-only route, which has since been removed.
- **Real calls hard-blocked from tests (REQ-118):** `retell_client.create_call` (the only place calls go out) refuses and raises
  `RealCallBlocked` for any of these:
  - `RETELL_REAL_CALLS_DISABLED=true`, or running under pytest (`PYTEST_CURRENT_TEST` / pytest loaded)
  - a test owner: `is_test`, an id starting `user_testowner`/`tscheck`/`r3a-`/`test`, or an @example.com/org/net or @test.com email
  - a request carrying any `X-Simulate-*` / `X-Test*` header
  - a fictional +1 NXX 555-01xx number

  "Call me now" returns 403 "Real calls are blocked for test accounts, test numbers and test runs." Seeded users are flagged
  `is_test`. Covered by `tests/test_real_call_block.py`, which checks that Retell's call list (`/v3/list-calls`) is unchanged
  before and after.
- **Pricing:** plans are now only `monthly_30` ($30/month Stripe subscription) and `founding_19` ($19 one-time). $99/month and
  $10/job are gone from the UI and the server. Existing accounts keep their stored plan label.
### Added
- Practice page `/practice`, reached from "Looks right" (or the "Practice" button on a confirmed card). It shows "Confirm your
  card first" if the card isn't confirmed.
- Open times: the next 7 days from the card's Hours, read once with Claude Haiku 4.5. With no hours it uses 9–5 weekdays and
  shows a note.
- 12 pretend customers generated from the card and the business type (Claude Sonnet 5.5): the 6 required types plus 6 realistic
  ones, as 3 rounds of 4.
- Text conversations: Claude Haiku 4.5 plays both the customer and the assistant, using only the card, kept lessons, reminders
  and open times. Max 12 messages, and the assistant always answers the customer's last message. The 4 chats run in parallel and
  play back live at about 1 message a second, with Fast-forward.
- Grading (Sonnet 5.5) of 5 steps plus the outcome, with Jev yes/no checks for disclosure, stop requested, stop honoured and
  booked:
  - Fact check: every $ amount must be on the card, and number/area claims that Claude flags are checked. A mistake shows
    "Mistake caught: I said X, the card says Y. Fixed." and adds a reminder for later rounds.
  - Offered times are checked against the open times.
- Lessons: 1–2 per round, kept only if they don't state or change a fact (word/number rules, card values, then Jev). Keep with
  the check, undo with the arrow, a "Kept lessons" list, and "Start round N".
- Booking-rate chart from the real outcomes.
- Driving test: 10 fresh customers, including a stop request and a price shopper. Pass = at least 6 booked and 100% on facts,
  disclosure and stop. A failed test lists the failed checks and offers "Practice more" (a focused round).
- Go Live is locked server-side (`POST /api/practice/go-live` returns 403) until a passed test on the current card fingerprint.
  Editing the card re-locks it with "Your card changed. Retake the driving test."
- Test hooks, one run each (ENABLE_TEST_HOOKS + preview host): `POST /api/test/practice/hooks`, which can plant a wrong fact,
  plant a bad time, plant a fact-changing lesson, force a generation failure or force a test fail.

## Phase 3 fix round 3a: repeat calls and call history (2026-10)
### Fixed
- **Facts lost on a call (root cause):** the merge checks that every number in a Call fact's value appears in the owner's quote.
  Retell transcripts spell numbers out ("I'm only open twenty hours", "fifty dollars"), so "20" and "$50" failed the check and
  those facts were dropped. The call records and recordings were never overwritten: each call already had its own record
  and object path. But the card page showed only the latest call, so call 1 looked replaced.
  Now spoken numbers are turned into digits before the check (`call_merge.spoken_digits`). Grounding still uses only the
  transcript of the call each fact came from.
- **The 2nd call re-asked everything (REQ-108..112):**
  - Questions are now: Conflicts, then Please-confirm items (new kind `confirm`), then Missing. The price/area check and the 3
    standard questions are asked only until answered once (`card.covered`).
  - Price/area checks list only website/file values, never "You" or "Call" values, and duplicate items are merged.
  - Retell prompt v2 gets `{{card_summary}}` (the current card, including website edits) and `{{previous_calls}}`.
  - Later calls open with the disclosure line, then "Welcome back. Last time we covered <topics>. I just have <N> quick things left."
  - With nothing left, `POST /api/calls/start` returns 409 "All caught up. Nothing left to ask." and no call is placed. The
    panel shows the same message and disables "Call me now". `GET /api/calls/state` now includes `remaining`.
### Added
- **Call history (REQ-113/114):** `GET /api/calls/history` (owner only). Each call gets a `number`, `topics` and
  `merge.learned`. The card page lists every call with its date, recording, transcript and facts learned.
- **"Updated on call N" (REQ-115/116):** when a later call changes a fact from an earlier call, the newer value is kept with
  `updated_on_call` and `previous_value`, and the Call tag shows "Updated on call N". Nothing else is removed.
- Tests: `backend/tests/test_round3a_calls.py` (JRN-70..77, simulated only, uses its own throwaway owners).

## Phase 3 follow-up — Retell live config (2026-10)
### Changed
- **Opener (REQ-105 supersedes REQ-77):** every call starts with exactly "Hi, this is <assistant name>, an AI assistant for
  <business name>. This call is recorded." (assistant name from the business; default Ava). There's no owner first name, and
  it's set as Retell's `begin_message`. "Do you have about five minutes…" follows as a separate sentence; callbacks put the
  disclosure first, then the apology.
- **Model fallback:** the call uses `RETELL_MODEL` (default `claude-4.5-haiku`). If that model's agent or call fails, it's
  retried once with `gpt-4.1`. The model actually used is stored on the call.
- `list-phone-numbers` v2 returns `{items: [...]}`; this format is now handled.
### Added
- **Latency log (REQ-106):** each real ended call writes a `call_latency` row (model, e2e/llm p50/p90, duration). It also logs a
  `CALL_LATENCY model=… e2e_p50=…` line. Report: `python backend/tests/retell_latency.py`.
- **Test hooks are off in production (REQ-107):** every hook (`X-Simulate-Retell`, `/api/test/calls/*`,
  `X-Simulate-Save-Failure`, `X-Simulate-Jev-Failure`) needs its env flag set to true AND a request host of
  `*.preview.emergentagent.com` or localhost. On any published or custom domain the hooks are ignored (404 or a normal
  request) whatever the env value is.

## Phase 3 — Teaching call via Retell AI (2026-10)
### Added
- **Teaching call panel** on `/card` with "Call me now" and "Type it instead". Calls go to the signup cell (E.164) from
  `RETELL_PHONE_NUMBER`, or from the first number found via `list-phone-numbers` when that isn't set. Only one call per owner can
  be active (unique partial index); a second tap returns the same call. While a call is active the panel shows
  "Calling you now…" with the call status.
- **Retell** (`retell_client.py`): calls the REST API directly (`/create-retell-llm`, `/create-agent`, `/v2/create-phone-call`,
  `/v2/get-call`, `/v2/list-phone-numbers`, `/list-voices`) using `RETELL_API_KEY` from backend settings only.
  - One Retell LLM (response engine `retell-llm`, `end_call` tool) + agent per model/voice/prompt version, created once and
    cached in `retell_config`.
  - Agent: max call 8 min, voicemail detection, hangs up after 30 s of silence.
  - Model is switchable: `RETELL_MODEL=claude-4.5-haiku|gpt-4.1`.
  - Voice presets map to Retell voices through `VOICE_PREFERENCES`, resolved against `list-voices` and cached.
  - With no key or a failed API call the panel shows "We couldn't place the call. Try again or type it instead."
- **Questions** (`call_questions.py`), built per call from the card: Conflicts → Missing (FAQs/Tone/Other skipped) → a quick
  check of up to 3 main prices + service area → 3 standard questions (emergencies/after-hours, never promise, what makes
  customers say no). Max 10. The opener is exactly as REQ-77; callbacks add an apology for getting cut off. Wording is generic
  and comes only from the card data.
- **Results by polling** (`calls.py` background worker every 3 s): get-call until ended, waiting up to 90 s for the recording.
  - The recording is copied to Object Storage (`GET /api/calls/{id}/recording`); `transcript_object` and latency are stored.
  - No answer or voicemail → "No answer. I'll try again at <time>." with one retry after 10 min, then "Still couldn't reach you."
  - Dropped with questions left → one automatic callback asking only the remaining questions.
  - A call still unresolved after 15 min is marked failed.
- **Merge** (`call_merge.py`, Claude Opus 5.5): owner answers become facts tagged "Call", each with an evidence quote that must
  appear in one of the owner's own (user-role) lines, and every number in the value must be in the quote; otherwise the fact
  is dropped. Facts said only by the assistant never get in.
  - Answered conflicts are removed and Missing items filled.
  - Unclear answers go to "Please confirm".
  - A call answer that differs from a "You" fact becomes a Conflict instead of overwriting it.
  - Never-promise and why-customers-say-no answers are saved as facts with `kind` set to `never_promise` / `say_no`.
  - Call facts are protected on re-study, like "You" facts.
- **Type it instead**: the same questions as text boxes; answers go through the same merge and are tagged "You".
- **Looks right** (`POST /api/card/confirm`): blocked with "Resolve N items first" while conflicts or Please-confirm items
  remain. Any later change to the card un-confirms it.
- **Test hooks** (only with `ENABLE_TEST_HOOKS=true`): `X-Simulate-Retell: 1` on `POST /api/calls/start`,
  `POST /api/test/calls/{id}/inject` (completed / no_answer / voicemail / dropped / error with a transcript_object), and
  `POST /api/test/calls/{id}/retry-now`.
- Latency report script: `backend/tests/retell_latency.py`.

## Phase 2 — AI studies the website + files → editable draft business card (2026-10)
### Added
- Study run (background asyncio job, progress saved in `study_runs`, polled via `GET /api/study/current`). It starts automatically
  when onboarding finishes; the card page also has a "Study my business" button (`POST /api/study/start`). Only one run per owner
  can be active (a unique partial index makes this a hard rule), so a reload or second tab shows the same run. Runs interrupted by a
  restart are marked failed on startup, and runs active for over 10 minutes count as stale.
- Website reader (`crawler.py`, `safe_fetch.py`): reads the home page plus same-domain links, ranked by services/pricing/about/contact/
  FAQ/area/hours/warranty keywords, max 10 pages, at most 2 pages per top-level path, query URLs skipped. Timeouts are 8 s per page,
  40 s overall, 2 MB per page.
  SSRF guard: http/https only, ports 80/443 only, every resolved IP must be public (private, loopback, link-local, metadata,
  reserved and IPv4-mapped addresses are blocked), and the connection is pinned to the vetted IP (TLS SNI keeps the real host name).
  Every redirect hop is checked again.
- File reader (`extractors.py`): TXT, DOCX (paragraphs + tables), PDF text (PyMuPDF). Scanned PDFs (no text layer) have up to
  6 pages rendered and transcribed by Claude vision. PNG/JPG/WEBP/HEIC (pillow-heif) are transcribed by Claude vision.
  Unreadable files show "We couldn't read <file name>".
- AI card builder (`ai_card.py`, `llm.py`): Claude Opus 5.5 (`claude-opus-5-5`) via the Emergent Universal key, falling back to
  Claude Sonnet 5.5 (`claude-sonnet-5-5`). Output is JSON facts/conflicts/missing. Grounding check on the server: a fact is dropped
  unless its evidence quote (normalized for case, whitespace, quotes and dashes) is found in the named source's text and every
  number in the value appears in that quote.
- Business card (`business_cards`, one per owner, version-locked updates) with sections Services, Prices, Service area, Hours,
  Fees, Warranty, FAQs, Tone, Other facts, plus Conflicts and Missing. Any section with no facts is listed under Missing.
- Owner edits (`/api/card/...`): edit, add or delete facts; resolve conflicts (pick one, or type a value); fill Missing items.
  Owner facts are tagged "You". Re-study never changes owner facts or facts the owner picked. A source that disagrees with them
  becomes a Conflict. Deleted AI facts and rejected conflict values stay gone after re-study.
- Extracted source text is stored per run in `study_sources`.
- New page `/card` (studying screen with live progress lines → draft card). The completion screen is replaced: finishing setup
  now opens the studying screen. "Edit setup" opens `/onboarding?edit=1`.
- Test hook: `X-Simulate-Save-Failure: 1` on card writes (needs `ENABLE_TEST_HOOKS=true`).
### Changed
- Removed business-specific copy (Q-14): landing badge/alt text/quote, form placeholders ("Your name", "Your business name",
  "yourbusiness.com"), website error now "Enter a valid website, like yourbusiness.com", the voice description, sample CSV notes,
  the Jev prompt and anchors, and the API title.

## Follow-up 1a — Jev CSV row sorting (2026-10)
### Added
- Customer CSV import now runs Jev (TypeSafe `jev-latest`, Emergent Universal key, `backend/jev.py`): one batched call per
  25 rows (max 5 in parallel, 8 s total timeout). A 200-row CSV sorts in under 1 s.
  - Blank or unclear `type` → Jev picks past_customer / open_quote (`type_source: "auto"`, `auto_sorted: true`, "auto-sorted" tag
    in the preview). Explicit valid types from the CSV are always kept (`type_source: "csv"`).
  - Junk rows (yes-probability ≥ 0.85) are left out of `contacts` and go to the new `flagged_rows` collection, shown as
    "N rows flagged as junk". "Keep" (`POST /api/contacts/flagged/{flag_id}/keep`) moves a row into contacts.
  - If Jev fails or times out: CSV type or the past_customer default, nothing flagged, and the screen shows
    "Auto-sorting unavailable, imported as-is" (`auto_sorting: "unavailable"` on the import).
- Test hooks for the failure path: header `X-Simulate-Jev-Failure: 1` (honoured only when `JEV_ALLOW_SIMULATED_FAILURE=true`),
  or `JEV_FORCE_FAIL=true` in backend/.env (needs a backend restart).
- The sample CSV now has 10 rows: 2 junk rows and 4 with no type.
- Junk guard (fix for real rows being dropped): a row counts as junk only if Jev's score is above 0.9. Rows with a real-looking
  phone or email need a score of at least 0.97. Placeholder numbers (555-555-5555, 123-456-7890, 000…, all one digit) and
  keyboard-mash emails (asdf@asdf.com) don't count as real (`backend/junk_rules.py`). Every Jev batch also includes labelled
  reference examples (real vs junk), so 1-row uploads are judged with context.

### Fixed
- Autosave race: a pending voice/details save is now sent (and awaited) on Continue and on leaving the step.

## Phase 1 — Signup + onboarding (2026-10)
### Added
- Landing page (logged out) with "Get started"; Emergent-managed Google login (httpOnly cookie, Bearer also accepted).
- One onboarding page, 5-step stepper with autosave + resume:
  1. Your name, business name, cell phone (validated, stored formatted + E.164), website (validated, normalized to `https://`).
  2. Business files → Emergent Object Storage (PDF/PNG/JPG/JPEG/WEBP/HEIC/DOCX/TXT, ≤15 MB, ≤10 files), remove = soft delete.
  3. Optional customer CSV → `contacts` (name, phone, email, type past_customer/open_quote, notes); imported/skipped counts,
     5-row preview, synthetic sample CSV download, "Skip for now". Re-upload replaces the previous import.
  4. Assistant voice (4 preset ids, default `friendly_calm`, `retell_voice_id` placeholder) + assistant name (default "Ava").
  5. Plans: $99/month (Stripe Checkout subscription), $19 founding member (one-time Checkout), $10 per booked job (no charge).
     Prices server-side only; "Paid" set only after re-reading the Checkout session from Stripe (status endpoint, refresh, webhook).
- Completion screen with "Coming next" label and saved-data summary; welcome email via Emergent-managed Resend (background task;
  failures logged + stored on the business, never block completion).
- Strict per-owner isolation: every query filters by `owner_id`; other owners' ids return 404.
- OpenAPI at `/api/openapi.json`, Swagger at `/api/docs`.
- Seed script for two test owners (`backend/seed_test_users.py`).

### Data model (ready for later phases)
`users`, `user_sessions`, `businesses` (one per owner: details, voice, plan, progress, welcome_email),
`business_files` (`study_status` for phase 2), `contacts` (`consent_status` for go-live), `contact_imports`, `payment_transactions`.

### Not built (later phases)
Website/file studying, teaching call, Retell, Twilio, simulator, driving test, go-live.
