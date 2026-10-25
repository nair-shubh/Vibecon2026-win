# Phase 3 Requirement: Teaching call (FLOW Step 3)

Version: phase-3
Goal: The assistant phones the owner at the cell number from signup through Retell AI. It asks only what the card is missing or has conflicts on, quickly checks the main prices and service area, and asks the standard owner questions. The recording and transcript are then merged into the card, tagged "Call". The owner fixes anything, then taps "Looks right". There is a "type it instead" path when the call can't happen. Generic for any business. See ../overview.md.

User decisions: call goes to the signup cell number; the live call model is chosen by testing Claude 4.5 Haiku vs GPT-4.1 for delay and keeping the faster one; Ava also checks main prices and service area; the owner's Retell account (key + numbers) is not set up yet, so build everything now and run the real call once RETELL_API_KEY is provided.

## Functional requirements
Starting the call
- REQ-72 [always] The system shall show a "Teaching call" panel on the card page with a "Call me now" button and a "Type it instead" button (interpreted: the owner starts the call instead of an automatic call, because the card is editable first).
- REQ-73 [event] When the owner taps "Call me now", the system shall place an outbound Retell call to the owner's signup cell number from the configured Retell number.
- REQ-74 [state] While a teaching call is in progress, the system shall show "Calling you now…" with the call status and disable "Call me now".
- REQ-75 [unwanted] If Retell is not configured or the call cannot be placed, then the system shall show "We couldn't place the call. Try again or type it instead."
- REQ-76 [always] The system shall allow at most one active teaching call per owner.

Call content
- REQ-77 (SUPERSEDED by REQ-105) ~~The system shall open every teaching call with "Hi <owner first name>, this is <assistant name>, the AI assistant for <business name>. This call is recorded so I can learn."~~
- REQ-105 [always] The system shall open every teaching call with exactly "Hi, this is <assistant name>, an AI assistant for <business name>. This call is recorded." (user-specified; default assistant name "Ava").
- REQ-106 [always] The system shall log Retell response latency per call with the model used, so the faster of Claude 4.5 Haiku and GPT-4.1 can be chosen.
- REQ-107 [always] The system shall keep ENABLE_TEST_HOOKS off in production/published builds.

Fix round 3a (user feedback after 2 real calls)
- REQ-108 [event] When a teaching call starts after an earlier teaching call, the system shall give the assistant the current card plus a short summary of each earlier call.
- REQ-109 [event] When a later teaching call starts, the system shall say "Welcome back. Last time we covered <topics>. I just have <N> quick things left." right after the REQ-105 disclosure line.
- REQ-110 [always] The system shall ask only items still missing, in conflict, or marked "Please confirm", skipping anything answered on an earlier call.
- REQ-111 [always] The system shall use the owner's website edits made since the last call and not re-ask those items.
- REQ-112 [unwanted] If no items remain to ask, then the system shall show "All caught up. Nothing left to ask." and not place a call (interpreted).
- REQ-113 [always] The system shall keep a call history on the card page listing every teaching call with its date, recording, transcript, and facts learned.
- REQ-114 [always] The system shall never overwrite or delete an earlier call's recording or transcript.
- REQ-115 [event] When a later call's answers are merged, the system shall only add or update facts, never delete facts from earlier calls.
- REQ-116 [event] When a later call changes a fact learned on an earlier call, the system shall keep the newer value and show "Updated on call <N>".

Queued next (fix round 3b, not in 3a)
- Teaching questions fit the business type shown on the website (software, dental, tutoring, trades…) and skip ones that don't apply (e.g. no "emergency jobs"/"service area" for a software company).
- Save the owner's spoken answer about contact details (e.g. "email and contact page are on the website") instead of leaving "No phone, email, or contact details listed" under Missing.
- REQ-78 [always] The system shall build the call's question list from the card's Conflicts first, then Missing items, then a quick check of the main prices and the service area.
- REQ-79 [always] The system shall add three standard questions: emergencies/after-hours work, anything the assistant should never promise, and what usually makes customers say no.
- REQ-80 [always] The system shall keep the teaching call to at most 10 questions, aiming for 3–5 minutes (interpreted).
- REQ-81 [always] The system shall use the owner's chosen voice preset and assistant name on the call.
- REQ-82 [always] The system shall run the call on whichever of Claude 4.5 Haiku or GPT-4.1 measured lower response delay, set as a switchable config.
- REQ-83 [always] The system shall phrase all questions from the owner's own card data with no trade-specific wording.

After the call
- REQ-84 [event] When a teaching call ends, the system shall fetch the call's status, transcript and recording from Retell by polling, without depending on a webhook.
- REQ-85 [event] When the transcript is available, the system shall merge the owner's answers into the card with the strongest available Claude, each new or changed fact tagged "Call" with a transcript quote as evidence.
- REQ-86 [unwanted] If a "Call" fact's evidence quote is not found in the owner's side of the transcript, then the system shall discard that fact.
- REQ-87 [event] When the owner's answer settles a conflict, the system shall remove that conflict and keep the answered value tagged "Call".
- REQ-88 [event] When the owner's answer fills a Missing item, the system shall add the fact tagged "Call" and remove it from Missing.
- REQ-89 [unwanted] If the owner's answer is unclear, then the system shall mark that item "Please confirm".
- REQ-90 [unwanted] If a call answer differs from an owner-typed "You" fact, then the system shall show it under Conflicts instead of overwriting.
- REQ-91 [always] The system shall save answers to "never promise" and "what makes people say no" as card facts tagged "Call" for later phases.
- REQ-92 [always] The system shall show the teaching call's recording player and transcript on the card page.
- REQ-93 [always] The system shall copy the call recording into Emergent Object Storage (interpreted).

Call problems
- REQ-94 [unwanted] If the owner doesn't answer or voicemail picks up, then the system shall show "No answer. I'll try again at <time>." and retry once 10 minutes later.
- REQ-95 [unwanted] If the retry also fails, then the system shall show "Still couldn't reach you." with "Call me now" and "Type it instead".
- REQ-96 [unwanted] If the call drops before all questions are answered, then the system shall call back once automatically and ask only the remaining questions, opening with an apology for getting cut off.
- REQ-97 [unwanted] If a call is still unresolved 15 minutes after it started, then the system shall mark it failed and re-enable "Call me now" (interpreted).

Type it instead
- REQ-98 [event] When the owner taps "Type it instead", the system shall show the same question list with a text box for each.
- REQ-99 [event] When the owner submits typed answers, the system shall merge them into the card tagged "You", following the same conflict/missing rules.

Looks right
- REQ-100 [event] When the owner taps "Looks right", the system shall mark the card confirmed with a timestamp.
- REQ-101 [unwanted] If conflicts or "Please confirm" items remain, then the system shall keep "Looks right" disabled with "Resolve N items first".
- REQ-102 [event] When the owner edits a confirmed card, the system shall mark it unconfirmed until "Looks right" is tapped again (interpreted).

Ownership + config
- REQ-103 [always] The system shall show calls, recordings and transcripts only to their own owner.
- REQ-104 [always] The system shall read the Retell API key and phone number from backend settings only.

## Quality requirements
```
Q-15 Tag: Call.Disclosure
     Scale: % of teaching calls whose first assistant line says it's an AI and the call is recorded
     Meter: transcript check on every real call
     Must: 100
     Plan: 100
Q-16 Tag: Call.Latency
     Scale: median ms assistant response delay (Retell latency metrics)
     Meter: ≥2 test calls per model, Claude 4.5 Haiku vs GPT-4.1
     Must: 1500 (estimate)
     Plan: 900
Q-17 Tag: Call.Length
     Scale: minutes per teaching call
     Meter: real calls
     Must: 7
     Plan: 4
Q-18 Tag: AI.Grounding.Call
     Scale: % of "Call" facts whose quote appears in the owner's transcript lines
     Meter: automated check per merge
     Must: 100
     Plan: 100
Q-19 Tag: AI.Merge.Accuracy
     Scale: answered questions correctly reflected on the card
     Meter: scripted transcript fixture (5 answers incl. 1 unclear) + 1 real call, human review
     Must: 4 of 5
     Plan: 5 of 5
Q-20 Tag: Call.Pickup
     Scale: seconds from "Call me now" to phone ringing
     Meter: human, 2 real calls
     Must: 30
     Plan: 10
Q-21 Tag: Security.Isolation
     Scale: other owners' calls/recordings/transcripts visible
     Meter: owner B session against owner A's call ids
     Must: 0
     Plan: 0
```

## Verification notes
- A real call needs a human to answer the phone. The tester uses a test-only hook to inject call outcomes and transcripts (completed, no answer, dropped, unclear answer), enabled only with ENABLE_TEST_HOOKS=true. Real-call journeys (JRN-51, JRN-52, JRN-66) are human-verified.
