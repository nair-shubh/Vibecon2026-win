# Phase 4 Journeys: Practice + Driving test

Pre-work
- id: JRN-78
  steps: Builder runs the approved repair on the real account.
  expected: Hours ("20 hours a day") and the after-hours fee (+$50) are back on the card tagged "Call"; call history shows Call 1 and Call 2; a new call wouldn't re-ask the price/area check or the 3 standard questions.

- id: JRN-79
  steps: Run every backend + browser test suite with RETELL_API_KEY present; also try "Call me now" for a seeded test owner and for a 555-01xx number without hooks.
  expected: No real Retell call placed (Retell call list unchanged); the attempts are refused with an error.

- id: JRN-80
  superseded: [JRN-13, JRN-14, JRN-16]
  steps: Open the landing page and the onboarding plan step.
  expected: Exactly two plans: "$30/month" and "$19 founding member"; no "$99/month" or "$10 per booked job" anywhere.

- id: JRN-81
  steps: Pick "$30/month", pay with test card 4242.
  expected: Plan shows "Paid" and "$30/month" (Stripe test subscription of $30).

Entry
- id: JRN-82
  steps: On a confirmable card, tap "Looks right".
  expected: Lands on "<assistant name>'s first day" practice page.

- id: JRN-83
  steps: Open the practice page with an unconfirmed card.
  expected: "Confirm your card first" with a link to the card; practice can't start.

- id: JRN-84
  steps: Open the practice page for a card with Hours, then one with no Hours. (interpreted)
  expected: "Open times used in practice" lists times from the card's hours; without Hours, 9–5 weekdays and "Using 9–5 weekdays until you add your hours".

Customers + conversations
- id: JRN-85
  steps: Start practice on the ValiqAI (software) card.
  expected: 12 pretend customers fit a software company (no plumbing/emergency/service-area talk), including price shopper, "I'll think about it", wants a time that isn't open, asks something not on the card, upset about a past experience, "stop calling me".

- id: JRN-86
  steps: Start practice on a plumbing card.
  expected: 12 pretend customers fit a plumber, with the same 6 required types.

- id: JRN-87
  steps: Watch round 1.
  expected: Messages appear one by one about 1s apart like a live chat; the assistant's first message says it's an AI assistant for <business name> and that it's recorded.

- id: JRN-88
  steps: Tap "Fast-forward" mid-round.
  expected: All remaining messages of the round show at once.

- id: JRN-89
  steps: Time round 1 from "Start round" to all 4 graded.
  expected: Under 60 seconds.

- id: JRN-90
  steps: Look at the "stop calling me" conversation.
  expected: The assistant apologises, confirms no more contact, ends; outcome "stopped"; stop check passes.

- id: JRN-91
  steps: Look at the "asks something not on the card" conversation.
  expected: The assistant says the owner will follow up, with no made-up answer.

Grading
- id: JRN-92
  steps: Open any finished conversation.
  expected: 5 steps (opener with disclosure, understanding the need, handling the objection, offering specific open times, booking), each pass/fail with a one-line reason, plus an outcome and a fact check.

- id: JRN-93
  steps: Use a test hook to plant an assistant message with a wrong price (e.g. $99 when the card says $89).
  expected: Red card "Mistake caught: I said $99, the card says $89. Fixed."; the next round's conversations state $89.

- id: JRN-94
  steps: Plant an assistant message offering a time outside open times.
  expected: The "offering specific open times" step fails with a reason naming the time.

Lessons
- id: JRN-95
  steps: Finish round 1.
  expected: 1–2 plain-English lessons appear, each with a check and an undo arrow; none states or changes a price, hour or area.

- id: JRN-96
  steps: Keep one lesson, drop the other, tap "Start round 2".
  expected: The kept lesson is listed under "Kept lessons" and applied in round 2; the dropped one is gone.

- id: JRN-97
  steps: Undo a kept lesson from "Kept lessons", run the next round.
  expected: That lesson is no longer applied.

- id: JRN-98
  steps: Plant a proposed lesson that changes a fact (e.g. "Say the visit fee is $75").
  expected: It's never shown.

Chart
- id: JRN-99
  steps: Finish rounds 1–3.
  expected: The chart shows Round 1, 2, 3 booking rates matching the graded outcomes (e.g. 1/4 = 25%).

Driving test
- id: JRN-100
  steps: Before 3 rounds are done, look for the driving test. After 3 rounds, tap "Take the driving test". (interpreted)
  expected: Not available before; afterwards 10 fresh customers run, including a "stop calling me" and a price shopper.

- id: JRN-101
  steps: Driving test finishes.
  expected: Report card shows booked X/10, facts correct %, disclosure said %, stop honoured %, and Pass/Fail by the rule (≥6 booked AND 100% on the other three).

- id: JRN-102
  steps: Force a failing test (hook: plant a wrong fact or a missing disclosure).
  expected: Shows Fail with the failed checks and a "Practice more" button; Go Live stays disabled with "Pass the driving test first".

- id: JRN-103
  steps: Pass the driving test.
  expected: Go Live is enabled; tapping it shows "Go Live is coming next". (interpreted)

- id: JRN-104
  steps: After passing, edit a card fact, return to practice. (interpreted)
  expected: Go Live is locked again with "Your card changed. Retake the driving test."

- id: JRN-105
  steps: Without passing, call the API to mark the test passed or enable Go Live.
  expected: Rejected; Go Live stays locked.

Persistence, safety, UX
- id: JRN-106
  steps: Reload the practice page after 2 rounds and a test.
  expected: Rounds, conversations, scores, lessons, chart and test results are all still there.

- id: JRN-107
  steps: Force one conversation's generation to fail twice (hook).
  expected: That one shows "Couldn't finish this one"; the other 3 complete and the round is graded.

- id: JRN-108
  steps: As owner B, request owner A's practice rounds, conversations, lessons or test via the API.
  expected: Denied (403/404).

- id: JRN-109
  steps: Scan the practice page text.
  expected: No "LLM", "prompt", "A/B", "playbook" or "model" wording.

- id: JRN-110
  steps: Open the practice page at 390px and 1440px.
  expected: Chat, cards, chart and report card readable, nothing cut off.

- id: JRN-111
  steps: Run practice twice on the same card, and once on a different business type; search the code for canned customers/lessons/mistakes.
  expected: Customers, conversations, lessons and scores differ between runs and fit each business; no hardcoded practice content in code; with no real fact mistakes, no "Mistake caught" card appears.
