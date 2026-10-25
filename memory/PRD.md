# PRD: Mike's AI Salesperson ("Booked") — VibeCon SF 2026

## Original problem statement
AI salesperson for a small plumbing shop. It learns the business, practices in a simulator, must pass a driving test before Go Live, then calls customers, books them and takes payment. Phase 1 = Step 1 of FLOW: signup and onboarding only. Full specs: /app/memory/product/overview.md, phase1/requirement.md (REQ-1..31, Q-1..6), phase1/journeys.md (JRN-1..23).

## Personas
- Owner (Mike): non-technical plumbing shop owner, one owner per business.
- Customer (Sarah): contacted later, no login.
- Judge: uses a test owner login.

## Architecture
- FastAPI (modular: core, auth_routes, onboarding_routes, files_routes, contacts_routes, payments_routes, storage, emailer, validation, csv_parser, catalog) + MongoDB + React (CRA, shadcn, Tailwind).
- Auth: Emergent Google OAuth -> httpOnly `session_token` cookie (Bearer also accepted).
- Files: Emergent Object Storage, path `booked/uploads/{owner_id}/{uuid}.{ext}`, soft delete.
- Payments: Stripe test key from pod env (`sk_test_emergent` via the Emergent Stripe proxy), raw stripe SDK, Checkout subscription ($99/mo) + one-time payment ($19). Paid is set only after re-reading the session from Stripe (status poll, refresh, webhook `/api/webhook/stripe`).
- Email: Emergent-managed Resend, `EMAIL_FROM_NAME=Booked`, background task, result stored on business.welcome_email.
- OpenAPI: /api/openapi.json, Swagger /api/docs.

## Implemented (2026-10, Phase 1)
- Landing + Get started, Google login, protected /onboarding.
- 5-step stepper with autosave + resume: details (validation, https normalization, E.164 phone), files, customer CSV (sample, counts, preview, skip), voice + name, plan + Stripe.
- Completion screen with "Coming next" and summary; welcome email.
- Per-owner isolation (404 for other owners' ids).
- Tested: 29/29 backend pytest, frontend flows, real Stripe $99 card payment -> Paid, welcome email 202.

## Implemented (2026-10, Follow-up 1a: Jev CSV sorting)
- Jev classifies blank/unclear contact types and flags junk rows on CSV import (batched 25 rows/call, 5 parallel; 200 rows ~0.4-3.5s).
- Junk rows go to `flagged_rows`; Keep moves them to contacts. Failure path imports as-is with a banner; test hook header `X-Simulate-Jev-Failure: 1`.
- Tested: 10/10 new pytest (backend/tests/test_phase1_jev_csv.py) + UI at 390px.

## Implemented (2026-10, Phase 2: AI studies website + files -> editable draft card)
- Background study run with persisted progress (one active per owner), SSRF-safe crawler (≤10 pages), TXT/DOCX/PDF/scanned PDF/image reading (Claude vision), Claude Opus 5.5 card extraction with server-side grounding check, Conflicts + Missing, owner edits tagged "You" that survive re-study, `/card` page.
- Measured: plumbing site + 4 files 58s / 56s (re-study), salon site + 4 files 69s; 0 ungrounded facts on card.

## Implemented (2026-10, Phase 3: Teaching call via Retell)
- Owner-started teaching call (Retell REST, retell-llm, cached LLM/agent per model+voice), questions built from the card, polling worker (no webhook), recording copied to object storage, Claude Opus merge tagged "Call" with owner-line grounding, Please confirm, no-answer retry, dropped callback, Type it instead, Looks right.
- Waiting on RETELL_API_KEY for real calls + latency comparison (claude-4.5-haiku vs gpt-4.1). Pipeline verified via test hooks (X-Simulate-Retell, /api/test/calls/{id}/inject).
- Retell live config (2026-10): the key and number are in backend .env only. Agents were created for both models, and the voice mapping checks out against list-voices. Opener updated per REQ-105, GPT-4.1 fallback added, call_latency log (REQ-106), and test hooks are host-gated so they never run on a published domain (REQ-107). Ready for the first real call.
- Phase 4 (2026-10): practice ("<assistant>'s first day") and the driving test at /practice.
  - Customers, chats, grades, mistakes, lessons, chart and the driving test are all generated live from the loaded card (Claude Haiku 4.5 / Sonnet 5.5 + Jev).
  - Go Live is gated server-side.
  - Pre-work: the user's call 1 was repaired, real calls are hard-blocked from tests, and pricing is now $30/month + $19 founding.
- 2026-10-25 Polish batch:
  - Demo seed loop: focus practice on the weakest steps, keeps only lessons for those steps, then retakes the test until it hits 8/10 with 100% facts, disclosure and stop. Capped at 6 attempts. The best real pass is snapshotted and restored if a later retake fails.
  - Judge welcome card (dismissible, with a "Welcome" link to reopen it) and a demo-only "Reset demo" button (403 for other accounts). Reset keeps the Do Not Call list, refuses and pauses while a call is in progress, and is idempotent.
  - Fact check fix (shared by practice, driving test and real-call grading): a customer's own quoted price that Ava attributes to them is OK, and so is a correct 2-3 item card sum stated with "total/plus/+". Off-card prices Ava offers, matches or promises, wrong sums, and wrong card prices are still caught.
  - Fact check now judges by meaning: Claude classifies each off-card $ mention as ours, a total, or someone else's number. Totals are checked against card sums, and if Claude fails the rule falls back to strict. No keyword lists.
  - Final capped run: attempt 1 was cut off by a code reload, attempt 2 scored 8/10 with 100% on facts, disclosure and stop. Go Live is unlocked and the snapshot is saved.
  - Demo accounts see "Ava is still finishing her driving test..." on a locked Go Live.
  - Card re-check (card_recheck.py): after every teaching call, and once as a startup backfill for real non-test, non-demo owners, Claude checks every open Please-confirm and Missing item against the owner's lines from all teaching calls. Answers are grounded to the exact quote, tagged "Call N" and use the latest answer. Matching existing facts close items; questions that don't fit the business are dropped; "You" facts are never overwritten; Go Live customer calls are never read. Only a real value change un-confirms the card.
  - BLOCKED: the Universal Key hit "Daily spend limit reached", so the backfill hasn't run on the ValiqAI card yet. It retries on every backend start until it succeeds.
  - 2026-10-25 All Claude calls now go through llm.py using the Anthropic SDK with ANTHROPIC_API_KEY. Tiers come from models.list (strong: opus-5-5, then sonnet-5-5; fast: haiku-5-5, then sonnet-5-5), can be overridden with CLAUDE_STRONG_MODELS / CLAUDE_FAST_MODELS, and fall back to the next tier on error. EMERGENT_LLM_KEY is used only when ANTHROPIC_API_KEY is missing or empty. Jev and file storage still use the Universal Key.
  - Backfill fixed (users with no is_test/is_demo fields were wrongly skipped) and run. ValiqAI: Please confirm is now empty, and Missing shows Payment methods, FAQs and Tone.


## Backlog
- P0 Phase 2: AI studies website + files -> draft business card (Claude via Universal key).
- P1: Stripe webhook signature verification; remove seeded test tokens before go-live; dev reset endpoint.
- P2: Subscription lifecycle (cancel/renew) handling, per-job metered billing once bookings exist, real voice samples (Retell mapping via voice preset id).
- 2026-10-25 UI redesign (Cogent-like, enterprise-clean):
  - Design system: Geist / Geist Mono, ink palette, 8/12px radius, no shadows, 1280px container.
  - Landing page: dark hero, real demo preview, timeline, stats, one pricing plan, final CTA. New /terms and /privacy pages.
  - App shell: sidebar / icon rail / bottom bar plus a Teach-Practice-Go Live progress bar. Card, Practice, Go Live and Results redesigned.
  - GET /api/public/demo-preview: demo account only, read-only. Shows practice numbers until real calls exist.
  - Shared chart uses P/X/T/R short ticks (max 8) with full names in the tooltip.
  - One shared next-step helper (components/app/nextStep.jsx) drives the top-right primary on Card, Practice, Go Live, Results and Settings, plus the progress bar: Finish your card → Run practice / Take driving test → Start calling → View results. "Looks right - start practice" is always solid and clickable; with open items it scrolls to and pulses Needs your answer.

