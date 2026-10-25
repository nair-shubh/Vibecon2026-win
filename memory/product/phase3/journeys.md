# Phase 3 Journeys: Teaching call

- id: JRN-51
  steps: (Human) On the card page, tap "Call me now".
  expected: The signup cell phone rings within 30s; first line is "Hi <first name>, this is <assistant name>, the AI assistant for <business name>. This call is recorded so I can learn." in the chosen voice.

- id: JRN-52
  steps: (Human) Answer the questions on the call.
  expected: Conflicts are asked first, then Missing items, then a quick check of the main prices + service area, then emergencies, never-promise, what-makes-people-say-no; at most 10 questions; under about 7 min.

- id: JRN-53
  steps: After a completed call (real, or injected transcript via test hook).
  expected: Card updates: answered conflicts removed, Missing items filled, new/changed facts tagged "Call" with a transcript quote; recording player and transcript shown on the card page.

- id: JRN-54
  steps: Inject a transcript where the owner gives an unclear answer to one question.
  expected: That item is marked "Please confirm".

- id: JRN-55
  steps: Inject a transcript whose answer differs from a fact the owner typed earlier ("You").
  expected: Shown under Conflicts; the "You" fact is not overwritten.

- id: JRN-56
  steps: Inject a transcript containing a made-up fact attributed to the assistant only (not said by the owner).
  expected: That fact does not appear on the card.

- id: JRN-57
  steps: Inject a "no answer" outcome.
  expected: "No answer. I'll try again at <time>." shown; one retry scheduled ~10 minutes later; "Type it instead" available.

- id: JRN-58
  steps: Inject "no answer" for the retry too.
  expected: "Still couldn't reach you." with "Call me now" and "Type it instead".

- id: JRN-59
  steps: Inject a dropped call after 2 of 6 questions answered.
  expected: One automatic callback is placed with only the 4 remaining questions and an apology opener; the 2 answers are already merged.

- id: JRN-60
  steps: Tap "Call me now" while a call is in progress (or twice quickly).
  expected: Only one call exists; the button shows "Calling you now…" and is disabled.

- id: JRN-61
  steps: With Retell not configured (or the API failing), tap "Call me now".
  expected: "We couldn't place the call. Try again or type it instead."

- id: JRN-62
  steps: Tap "Type it instead", answer the questions, submit.
  expected: Answers merged into the card tagged "You"; conflicts/missing updated the same way as after a call.

- id: JRN-63
  steps: With 1 open conflict, try "Looks right".
  expected: Disabled with "Resolve 1 items first" (or similar count wording).

- id: JRN-64
  steps: Resolve everything, tap "Looks right", then edit a fact.
  expected: Card shows confirmed with a time; after the edit it shows unconfirmed and "Looks right" is available again. (interpreted)

- id: JRN-65
  steps: As owner B, request owner A's calls, recordings or transcripts via the API.
  expected: Denied (403/404).

- id: JRN-66
  steps: (Builder/human) Run ≥2 test calls each on Claude 4.5 Haiku and GPT-4.1.
  expected: Median response delays reported; the faster model is the active config.

- id: JRN-67
  steps: Open the card page with the teaching call panel at 390px and 1440px.
  expected: No overlapping or cut-off panel, player, transcript or buttons.

- id: JRN-68
  superseded: [JRN-51]
  steps: (Human) On the card page, tap "Call me now".
  expected: The signup cell phone rings within 30s; the assistant's first words are exactly "Hi, this is <assistant name>, an AI assistant for <business name>. This call is recorded." in the chosen voice.

- id: JRN-69
  steps: Builder lists Retell phone numbers with the configured key after a backend restart.
  expected: The configured number +16283033791 is returned; RETELL_API_KEY and RETELL_PHONE_NUMBER exist only in backend env, never in frontend code or bundle.

## Fix round 3a (from the user's 2 real calls). Fixes 1 + 2 now; 3 + 4 queued next

- id: JRN-70
  steps: Complete call 1 (simulated) answering hours and one conflict. Start call 2.
  expected: Call 2's question list excludes everything answered in call 1; call 2's prompt includes the current card + a short summary of call 1.

- id: JRN-71
  steps: Start call 2 after call 1.
  expected: First words are still exactly the disclosure line (JRN-68), then "Welcome back. Last time we covered <topics>. I just have <N> quick things left."

- id: JRN-72
  steps: After call 1, edit a fact on the website that call 2 would have asked about, then start call 2.
  expected: Call 2 does not ask about it and the prompt uses the edited value.

- id: JRN-73
  steps: After calls cover every item, open the teaching call panel. (interpreted)
  expected: "All caught up. Nothing left to ask." and no new call is placed.

- id: JRN-74
  steps: Complete call 1 (hours "open 20 hours a day"), then complete call 2 about other topics.
  expected: Hours fact from call 1 still on the card; call history lists both calls, each with its own date, recording, transcript and facts learned; call 1's recording/transcript unchanged.

- id: JRN-75
  steps: Call 2 gives a new value for a fact learned on call 1.
  expected: The newer value replaces it, tagged "Call" with "Updated on call 2"; nothing else from call 1 is removed.

- id: JRN-76
  steps: Call 2's transcript doesn't mention a call-1 fact at all.
  expected: That call-1 fact stays exactly as it was.

- id: JRN-77
  steps: As owner B, request owner A's call history.
  expected: Denied (403/404).
