# Phase 2 Journeys: AI studies website + files → editable business card

- id: JRN-29
  superseded: [JRN-19]
  steps: Finish onboarding with a real public small-business website and 2 uploaded files.
  expected: Studying screen appears immediately (not the old "Coming next" screen); welcome email still sent.

- id: JRN-30
  steps: Watch the studying screen.
  expected: Progress lines name each source, e.g. "Reading your website (N pages)…", "Reading <file name>…", "Reading <N> past customers…" (if contacts exist).

- id: JRN-31
  steps: Reload the studying screen mid-run, or open it in a second tab.
  expected: Same run's progress continues; no second run starts.

- id: JRN-32
  steps: Wait for the run to finish.
  expected: Draft card shows sections Services, Prices, Service area, Hours, Fees, Warranty, FAQs, Tone, Other facts (empty sections shown under Missing). Done within 3 minutes.

- id: JRN-33
  steps: Look at any AI fact on the card.
  expected: It shows a source tag "Website" with the page address or "File" with the file name, plus a short evidence quote; the quote is really in that source.

- id: JRN-34
  steps: Upload a price list (PDF or TXT) stating a price that differs from the same price on the website, then run "Study my business".
  expected: Conflicts lists both values with their sources.

- id: JRN-35
  steps: Upload a photo (JPG/PNG) of a printed price sheet, study.
  expected: Prices from the photo appear on the card tagged "File" with the photo's name.

- id: JRN-36
  steps: Upload a scanned PDF (image-only, no text layer) with prices, study. (interpreted)
  expected: Its prices appear tagged "File" with that file name.

- id: JRN-37
  steps: Upload a corrupt/unreadable file, study.
  expected: "We couldn't read <file name>" shown; card still built from other sources.

- id: JRN-38
  steps: Set the website to an address that doesn't exist or returns almost no text, study.
  expected: "We couldn't read much from your website. You can add facts yourself." Card built from files.

- id: JRN-39
  steps: No readable website and no files, study.
  expected: Empty card with every section listed under Missing.

- id: JRN-40
  steps: Set the website to http://localhost, http://127.0.0.1:8001, http://169.254.169.254, or a 10.x address, study.
  expected: The address is never fetched; treated as unreadable website.

- id: JRN-41
  steps: Edit a fact's value, reload.
  expected: New value kept, source tag now "You".

- id: JRN-42
  steps: Add a new fact to Hours, then delete another fact, reload.
  expected: Added fact shows tagged "You"; deleted fact gone.

- id: JRN-43
  steps: On a conflict, pick one value. On another conflict, type a different value.
  expected: Both conflicts disappear; picked fact kept with its original source; typed fact tagged "You".

- id: JRN-44
  steps: Fill in a Missing item (e.g. service area).
  expected: It leaves Missing and appears in its section tagged "You".

- id: JRN-45
  steps: Edit 2 facts, then run "Study my business" again.
  expected: Both edited facts unchanged; if the source disagrees with an edit, it appears under Conflicts, not overwritten. (interpreted)

- id: JRN-46
  steps: Make an edit while the save request fails.
  expected: Typed text stays in the field; "Couldn't save. Try again." shown.

- id: JRN-47
  steps: As owner B, request or edit owner A's card/facts via the API.
  expected: Denied (403/404); A's card unchanged.

- id: JRN-48
  steps: Study a real non-plumbing service business website (e.g. salon, HVAC, cleaner).
  expected: Card reflects that business's own services/prices/hours; no plumbing or "Mike" wording anywhere.

- id: JRN-49
  steps: Open the business card page at 390px and 1440px.
  expected: No overlapping or cut-off facts, tags, or buttons.

- id: JRN-50
  superseded: [JRN-3]
  steps: Enter phone "123" and website "not a site", try to continue.
  expected: "Enter a valid phone number" and "Enter a valid website, like yourbusiness.com" appear; cannot continue.
