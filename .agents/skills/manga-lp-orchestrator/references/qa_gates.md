# Manga LP QA Gates

Use these gates before approving an Image2 manga LP.

## DPro QA

- Record YouTube app id, media type, sort order, query date, and source tool.
- Record fetched count, script-present count, adopted count, and exclusion reasons.
- State clearly that DPro `cost_difference` and related metrics are acquisition proxies, not CVR or sales proof.

## Image2 Provenance QA

- Every final panel must have a source Image2 PNG.
- Every final WebP must be derived only by compression or resizing from an Image2 source.
- Reject any panel if persuasive copy, speech bubbles, CTA labels, logos, or claim text were added after Image2 generation.
- Reject visible copy-paste of existing assets unless the user explicitly approved a compositing workflow.

## Character Consistency QA

- Confirm the character sheet exists for every primary character.
- Compare panels against the character bible for hair, clothing, age, role, and expression range.
- Record consistency status per character and per panel.
- Block final approval if a primary character changes identity, outfit family, or apparent age without a scripted reason.

## Style Exploration QA

- When the owner asks for multiple visual directions, verify that each direction is generated as a separate image or separately reviewable asset.
- Reject a single 10-up image as the only exploration artifact if the owner needs genuinely different art directions; contact sheets tend to average styles.
- Check that the explored styles differ in line weight, face ratio, silhouette, color system, background density, UI expression, and emotional temperature.
- Do not enforce character consistency during style exploration. Lock consistency only after a direction is selected.
- After selection, record the chosen direction and convert it into a character bible before generating production pages.

## Manga Page Craft QA

- Do not require a fixed panel count. Confirm each page's panel count matches its information density and emotional beat.
- Check `single_large_panel`, `two_beat_page`, `three_panel_page`, and `four_panel_page` decisions against the script.
- One-line / one-emotion pages should usually use a large panel, silence, hand/face acting, and negative space rather than many small panels.
- Report exchanges, problem diagnosis, and turn-taking scenes may use 2-3 panels.
- Chaotic scenes, page-turn hooks, and impact reveals may use 3-4 panels only when the scene has distinct beats.
- Mark pages as `over_fragmented` when panel count dilutes a simple emotional beat.
- Mark pages as `under_staged` when an information-heavy page is left as a flat single illustration.

## Silent Panel Intent QA

- Treat silent panels as permission-based, not neutral. A textless or low-text panel must earn its place.
- Required allowed intent labels:
  - `emotional_pause`: a needed breath, shame, awe, relief, or grief that reads through face/hand/body acting.
  - `reaction`: a meaningful reaction that changes reader expectation or character relationship.
  - `visual_proof`: proof detail, mechanism detail, dashboard/result evidence, or before/after contrast that cannot be conveyed as well by dialogue.
  - `suspense_hook`: an unmistakable setup for the next reveal.
  - `transition_bridge`: a clear time/place/state transition that prevents reader confusion.
  - `foreshadow`: a planted object, line-of-sight, document, UI state, or behavior that will pay off later.
  - `payoff`: a visual callback that completes an earlier setup.
  - `cta_readiness`: a final reassurance, proof pause, or decision beat that lowers the last resistance.
- For each silent or low-text panel, record:
  - `page_id` / `panel_id`
  - `intent_label`
  - `reader_state_delta`
  - `previous_next_bridge`
  - `why_silent_is_better_than_text`
  - `risk_if_removed`
  - `remediation_policy`: `KEEP`, `ADD_LINE`, `ADD_VISUAL_MEANING`, `MERGE`, `DELETE`, or `REFRAME`
- Mark `KEEP` only when the panel's story job is visible without explaining it in a review note.
- Use `ADD_LINE` when the panel needs a short spoken line, thought bubble, or narration to make the beat readable.
- Use `ADD_VISUAL_MEANING` when the line should stay silent but the image needs a stronger signal such as glow, screen state, object close-up, expression change, gaze direction, hand action, or environmental contrast.
- Use `MERGE` or `DELETE` when the panel repeats information already carried by the neighboring panels.
- Use `REFRAME` when the panel should remain in the page but its job must change, for example from generic laptop-watching to "the screen starts glowing" or "the protagonist realizes this is not just an auto-send tool."
- Block final approval if any silent panel is decorative, generic, repeated, atmosphere-only, or only exists because Image2 filled space.
- Keep `silent_panel_intent_audit.json` near the deliverable and summarize any regenerated pages in `final_decision.md`.

## OCR And Copy QA

- OCR every final panel when an image-understanding API is available.
- Check CTA spellings, especially final buttons.
- Check adjacent panels for copy repetition.
- Check same-panel copy for duplicate phrases and unintended hallucinated labels.
- Block final approval on high-risk CTA typos or unreadable offer text.
- Keep `script_text` and `visible_text` separate when owner copy includes manuscript notation.
- `visible_text` must not include script-only speaker labels, inner-voice labels, production brackets, or outer quote marks used only to denote manuscript dialogue unless explicitly approved.
- Japanese quotation marks should appear only when they are semantically part of the reader-facing copy, not merely because the script used them to mark speech or monologue.
- Block final approval if OCR finds leaked labels such as `スタッフA:`, `モノローグ:`, `ナレーション:`, `P1`, `コマ`, or production instructions.

## LP Display QA

- Verify mobile at 390px viewport and desktop at 900px viewport.
- Required pass conditions:
  - `bodyWidth == viewportWidth`
  - mobile container width is 390px
  - desktop container width is 720px
  - CTA hotspots count is 6
  - missing image count is 0
  - all final images load successfully

## Final Decision

`final_decision.md` must include:

- Overall status: PASS, PASS_WITH_WARNINGS, or BLOCKED.
- Blocking issues, if any.
- Residual risks.
- Files that should be reviewed by the user.
