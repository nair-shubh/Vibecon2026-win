# Phase 2 Requirement: AI studies the website + files → editable draft business card (FLOW Step 2)

Version: phase-2
Goal: Right after signup, the AI reads the owner's real website and every uploaded file. It builds a draft business card where every fact shows its source, plus a "Missing" list and a "Conflicts" list. The owner can fix, add, or remove facts right away. Must work for ANY service business (no plumbing or "Mike" hardcoding). See ../overview.md. No phone calls this phase.

User decisions: no sample/demo website or files (real website + owner's own files only); owner CAN edit the draft card in this phase; nothing hardcoded to one business or trade.

## Functional requirements
Study run
- REQ-39 [event] When the owner finishes onboarding, the system shall start a study run automatically and show the studying screen.
- REQ-40 [always] The system shall show a "Study my business" button on the business card page for owners who have finished onboarding.
- REQ-41 [state] While a study run is in progress, the system shall show live progress lines naming each source, e.g. "Reading your website (6 pages)…", "Reading <file name>…", "Reading <N> past customers…".
- REQ-42 [unwanted] If the owner opens the studying screen in a second tab or reloads it, then the system shall show the same run's current progress without starting a new run.
- REQ-43 [event] When a study run finishes, the system shall show the draft business card.

Website reading
- REQ-44 [always] The system shall read the owner's website home page plus same-domain linked pages, prioritising services, pricing, about, contact, FAQ, service area pages, up to 10 pages (interpreted).
- REQ-45 [always] The system shall only fetch public http/https addresses on the owner's site domain.
- REQ-46 [unwanted] If the website address resolves to a private, local, or internal network address, then the system shall refuse to fetch it.
- REQ-47 [unwanted] If the website cannot be reached or yields almost no text, then the system shall continue with files and show "We couldn't read much from your website. You can add facts yourself."

File reading
- REQ-48 [always] The system shall read text from every uploaded PDF, DOCX and TXT file.
- REQ-49 [always] The system shall read photos and images (PNG, JPG, JPEG, WEBP, HEIC) of documents such as paper price sheets.
- REQ-50 [always] The system shall read scanned PDFs that have no text layer by reading their pages as images (interpreted).
- REQ-51 [unwanted] If a file cannot be read, then the system shall show "We couldn't read <file name>" and continue with the other sources.
- REQ-52 [unwanted] If there is no website text and no readable file, then the system shall show an empty card with every section listed under Missing.

Draft business card
- REQ-53 [always] The system shall build the card with sections: Services, Prices, Service area, Hours, Fees (visit fee, after-hours/emergency fee, others), Warranty, FAQs, Tone, Other facts.
- REQ-54 [always] The system shall tag every fact with its source: "Website" with the page address, or "File" with the file name.
- REQ-55 [always] The system shall store a short quote from the source text as evidence for every AI-extracted fact.
- REQ-56 [unwanted] If an AI-extracted fact's evidence quote is not found in the source text, then the system shall discard that fact.
- REQ-57 [always] The system shall never add a fact, price, area or promise that is not in a source or entered by the owner.
- REQ-58 [always] The system shall list important card items with no fact under "Missing", e.g. "No service area listed".
- REQ-59 [always] The system shall list facts where sources disagree under "Conflicts", showing each value and its source, e.g. "Website says $99 visit fee, <file name> says $89".
- REQ-60 [always] The system shall derive all card content from the owner's sources, with no business-, trade- or city-specific values in prompts or UI copy (interpreted).
- REQ-61 [always] The system shall use the strongest Claude model available through the Emergent Universal LLM key for reading and building the card.

Owner edits
- REQ-62 [event] When the owner edits a fact's value, the system shall save it and tag its source "You".
- REQ-63 [event] When the owner adds a fact to a section, the system shall save it tagged "You".
- REQ-64 [event] When the owner deletes a fact, the system shall remove it from the card.
- REQ-65 [event] When the owner picks one value for a conflict, the system shall keep that fact and remove the conflict.
- REQ-66 [event] When the owner types a different value for a conflict, the system shall save it tagged "You" and remove the conflict.
- REQ-67 [event] When the owner fills in a Missing item, the system shall add the fact tagged "You" and remove it from Missing.
- REQ-68 [unwanted] If an edit fails to save, then the system shall keep the owner's text in the field and show "Couldn't save. Try again."
- REQ-69 [event] When the owner runs "Study my business" again, the system shall keep every owner-edited fact unchanged (interpreted).
- REQ-70 [unwanted] If a new study finds a source value that differs from an owner-edited fact, then the system shall show it under Conflicts instead of overwriting.

Ownership
- REQ-71 [always] The system shall show and change a business card only for its own owner.

## Quality requirements
```
Q-7  Tag: AI.Grounding
     Scale: % of AI-extracted facts whose evidence quote appears in the named source text
     Meter: automated check across 3 real small-business websites + 2 files
     Must: 100
     Plan: 100
Q-8  Tag: AI.Recall
     Scale: % of clearly stated prices/fees/hours/areas on the site + files that appear on the card
     Meter: manual review of 2 real sites + 1 price list, count hits
     Must: 70 (estimate)
     Plan: 90
Q-9  Tag: AI.Conflicts
     Scale: planted website-vs-file price conflicts detected
     Meter: upload a file whose price differs from the website's, 3 trials
     Must: 2 of 3
     Plan: 3 of 3
Q-10 Tag: Performance.StudyTime
     Scale: seconds from onboarding complete to card shown (website ≤10 pages + 3 files)
     Meter: timed runs, 3 trials
     Must: 180
     Plan: 60
Q-11 Tag: Security.SSRF
     Scale: internal/private addresses fetched
     Meter: website set to localhost, 127.0.0.1, 169.254.169.254, 10.x, a private hostname
     Must: 0
     Plan: 0
Q-12 Tag: Data.EditDurability
     Scale: owner edits lost after reload or re-study
     Meter: edit 3 facts, reload, re-study, 3 trials
     Must: 0
     Plan: 0
Q-13 Tag: Security.Isolation
     Scale: other owners' cards visible or editable
     Meter: owner B session against owner A's card/fact ids
     Must: 0
     Plan: 0
Q-14 Tag: Generality
     Scale: hardcoded business/trade-specific strings in prompts or UI
     Meter: code search + run on a non-plumbing business site (e.g. a salon or HVAC)
     Must: 0
     Plan: 0
```
