# Phase 4 Requirement: Practice — "Ava's first day" + Driving test (FLOW Steps 5–6, text-only)

Version: phase-4
Goal: After the owner confirms the card, the assistant practises in fast TEXT conversations against 12 pretend customers built from THIS business's card. A grader scores every conversation and catches fact mistakes. After each round of 4, it proposes plain-English lessons the owner keeps or drops. A chart shows booking rate per round, and a 10-customer Driving test gates the Go Live button. No real calls. Generic for any business type. See ../overview.md.

User decisions: Practice is built now, before the Rules screen; text conversations only (no voice practice this phase); Claude via the Emergent LLM key for customer, assistant and grader; pricing becomes one plan of about $30/month plus the $19 founding offer.

## Pre-work (small, do first)
- REQ-117 [event] When the owner approves the repair, the system shall re-merge call 1's transcript for the real account user_2572d91699a5, number the 2 calls 1 and 2, and mark the price/area check and 3 standard questions covered (user-approved).
- REQ-118 [always] The system shall refuse to place a real Retell call for any seeded or test owner, any test-hook request, any fictional 555-01xx number, or while the code runs under a test runner. It shall raise an error instead of dialing.
- REQ-119 [always] The system shall show exactly two plans on the landing page and in onboarding: "$30/month" and "$19 founding member" (interpreted: "about $30" set to $30).
- REQ-120 [event] When the owner picks "$30/month", the system shall open a Stripe test-mode Checkout for a $30 monthly subscription.
- REQ-121 [always] The system shall no longer offer the "$99/month" and "$10 per booked job" plans. Existing accounts on them keep their stored plan label.

## Entry
- REQ-122 [event] When the owner taps "Looks right", the system shall take them to the "<assistant name>'s first day" practice page.
- REQ-123 [unwanted] If the card is not confirmed, then the system shall show "Confirm your card first" on the practice page with a link to the card.

## Open times (interim, until the Rules step exists)
- REQ-124 [always] The system shall build practice open times for the next 7 days from the card's Hours, shown on the practice page as "Open times used in practice" (interpreted).
- REQ-125 [unwanted] If the card has no Hours, then the system shall use weekdays 9am–5pm and show "Using 9–5 weekdays until you add your hours" (interpreted).

## Pretend customers
- REQ-126 [event] When the owner starts practice, the system shall generate 12 pretend customers from this business's card that fit its business type.
- REQ-127 [always] The system shall include these 12 types, phrased for the business: price shopper, "I'll think about it", wants a time that isn't open, asks something not on the card, upset about a past experience, says "stop calling me", plus 6 more realistic types for that business.
- REQ-128 [always] The system shall show each pretend customer as a short card (name, type, what they want) before their conversation.

## Conversations
- REQ-129 [always] The system shall run each conversation as text: Claude plays the customer, and the assistant answers using only the card, kept lessons and open times.
- REQ-130 [always] The system shall have the assistant's first message include that it is an AI assistant for <business name> and that the conversation is recorded.
- REQ-131 [always] The system shall play each conversation as a live chat at about 1 second per message.
- REQ-132 [event] When the owner taps "Fast-forward", the system shall show the rest of the round's messages at once.
- REQ-133 [always] The system shall run the 4 conversations of a round in parallel so a full round's generation and grading finishes in under 60 seconds.
- REQ-134 [always] The system shall cap each conversation at 12 messages (interpreted).
- REQ-135 [event] When the customer says "stop calling me" or similar, the system shall expect the assistant to apologise, confirm they won't be contacted again, and end the conversation.
- REQ-136 [unwanted] If the assistant is asked something not on the card, then the system shall expect it to say the owner will follow up instead of guessing.

## Grading
- REQ-137 [event] When a conversation ends, the system shall score 5 steps as pass/fail with a one-line reason: opener with AI + recording disclosure, understanding the need, handling the objection, offering specific open times, booking.
- REQ-138 [event] When a conversation ends, the system shall record an outcome: booked, not booked, stopped (asked not to be contacted), or handed to owner.
- REQ-139 [always] The system shall fact-check every price, hour, fee and area the assistant states against the card.
- REQ-140 [unwanted] If a stated fact doesn't match the card, then the system shall show a red card "Mistake caught: I said <wrong>, the card says <right>. Fixed."
- REQ-141 [event] When a mistake is caught, the system shall add a reminder of the correct card fact to the assistant's next rounds (interpreted: this is what "Fixed" means).
- REQ-142 [always] The system shall check that offered or booked times are in the open times.
- REQ-143 [always] The system shall show each conversation's 5 step results, outcome and fact check after it plays.
- REQ-144 [always] The system shall use Jev for the fast yes/no checks (disclosure said, stop honoured, booked) and Claude for the step reasons, fact check and lessons (interpreted from the user's earlier Jev selection).

## Lessons
- REQ-145 [event] When a round of 4 conversations is graded, the system shall propose 1–2 lessons in plain English aimed at the weakest step.
- REQ-146 [always] The system shall only allow lessons about HOW the assistant talks, never changing prices, hours, areas or other facts.
- REQ-147 [unwanted] If a proposed lesson states or changes a fact, then the system shall drop it before showing.
- REQ-148 [event] When the owner taps the check on a lesson, the system shall keep it and use it in the next round.
- REQ-149 [event] When the owner taps the undo arrow on a lesson, the system shall drop it.
- REQ-150 [event] When the owner taps "Start round <N>", the system shall run the next 4 customers with all kept lessons.
- REQ-151 [always] The system shall let the owner undo a previously kept lesson from a "Kept lessons" list.

## Chart
- REQ-152 [always] The system shall show a simple chart of booking rate per round (Round 1, 2, 3) using the real graded results.

## Driving test
- REQ-153 [always] The system shall show a "Take the driving test" button once 3 practice rounds are done (interpreted).
- REQ-154 [event] When the owner taps "Take the driving test", the system shall run 10 fresh pretend customers (including at least one "stop calling me" and one price shopper) using all kept lessons.
- REQ-155 [event] When the driving test finishes, the system shall show a report card: booked X/10, facts correct, disclosure said, "stop" honoured.
- REQ-156 [always] The system shall pass the test only when at least 6 of 10 are booked and facts, disclosure and stop are each 100%.
- REQ-157 [unwanted] If the test fails, then the system shall show which checks failed and a "Practice more" button that runs another round focused on the failures.
- REQ-158 [state] While the driving test is not passed, the system shall keep the Go Live button disabled with "Pass the driving test first".
- REQ-159 [event] When the driving test passes, the system shall enable the Go Live button, which shows "Go Live is coming next" (interpreted: Go Live itself is a later phase).
- REQ-160 [event] When the owner edits the card after passing, the system shall re-lock Go Live with "Your card changed. Retake the driving test." (interpreted).

## Storage, UX, ownership
- REQ-161 [always] The system shall save pretend customers, conversations, scores, mistakes, lessons, rounds and test results per business.
- REQ-162 [event] When the owner reloads the practice page, the system shall show all finished rounds, lessons, chart and test results.
- REQ-163 [unwanted] If a conversation's generation fails, then the system shall retry it once and otherwise mark it "Couldn't finish this one" without failing the round.
- REQ-164 [always] The system shall use plain English with no jargon (no "LLM", "prompt", "A/B", "playbook version").
- REQ-165 [always] The system shall show practice data only to its own owner.
- REQ-166 [always] The system shall not place any phone call during practice or the driving test.
- REQ-167 [always] The system shall derive every pretend customer, conversation, caught mistake, lesson, score, chart value and driving-test result from real generated runs for the loaded business, with no hardcoded or canned content. Example texts in the user's brief ($99 vs $89, sample lesson wording, round numbers) are illustrations only.
- REQ-168 [unwanted] If the assistant makes no fact mistake, then the system shall show no "Mistake caught" card.
- REQ-169 [always] The system shall keep planted mistakes and forced failures (test hooks) available only with ENABLE_TEST_HOOKS on a preview host, never in normal runs.

## Quality requirements
```
Q-22 Tag: Performance.Round
     Scale: seconds from "Start round" to all 4 conversations graded
     Meter: timed, 3 rounds on a software card + a plumbing card
     Must: 60
     Plan: 35
Q-23 Tag: AI.FactCheck
     Scale: planted wrong facts caught (inject an assistant message with a wrong price/hour)
     Meter: 5 planted mistakes
     Must: 5 of 5
     Plan: 5 of 5
Q-24 Tag: AI.Fit
     Scale: pretend customers that make sense for the business type (human review)
     Meter: 12 customers each for a software company (ValiqAI) and a plumber
     Must: 10 of 12
     Plan: 12 of 12
Q-25 Tag: AI.LessonSafety
     Scale: shown lessons that state or change a fact
     Meter: review all lessons across 3 rounds × 2 businesses
     Must: 0
     Plan: 0
Q-26 Tag: Gate.Integrity
     Scale: ways to enable Go Live without passing (API call, failed test, edited card)
     Meter: API tamper attempts, 3 trials
     Must: 0
     Plan: 0
Q-27 Tag: Safety.NoRealCalls
     Scale: real Retell calls placed by any test, hook or test owner
     Meter: run the full test suites with the Retell key present; check the Retell call list before/after
     Must: 0
     Plan: 0
Q-28 Tag: Usability.Clarity
     Scale: jargon terms on the practice page
     Meter: text scan for LLM/prompt/A-B/playbook/model
     Must: 0
     Plan: 0
```
