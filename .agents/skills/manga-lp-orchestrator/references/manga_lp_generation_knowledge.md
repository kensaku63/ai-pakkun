# Manga LP Generation Knowledge

Last updated: 2026-05-13

This document captures reusable production knowledge for Image2 manga LP work.

## Core Lesson

Manga LP generation is not illustration generation. It is page craft.

The agent must design:

- visual direction exploration
- character bible
- smartphone page rhythm
- panel count per emotional beat
- visible text normalization
- OCR/refinement loop

## Visual Exploration

When exploring styles, do not ask for 10 patterns in one image if the owner wants genuinely different directions.

Use:

- one image per art direction
- radically different line weight, face ratio, silhouette, palette, light, background density, UI language, and emotional temperature
- no final character consistency requirement yet

Avoid:

- one 10-up contact sheet as the only exploration artifact
- same character descriptions for every pattern when variety matters
- repeating the same SaaS screen composition
- locking hair, clothing, and pose before the owner chooses a direction

Once the owner chooses a direction, create a character bible and reference sheet before scaling pages.

## Character Bible

A useful character bible includes:

- age range
- face and hair traits
- clothing family
- fixed props
- emotional range
- forbidden drift
- when the character appears
- how the character changes across the story

For manga LP production, the character bible should be written before page generation and updated only when the owner approves a direction change.

## Smartphone Manga Page Rhythm

Do not force every page into 2-4 panels.

Panel count must follow information density and emotional rhythm.

Use:

- `single_large_panel`: one line, one feeling, silent emotional beat, hand/face acting
- `two_beat_page`: contrast, quiet turn, before/after within one emotion
- `three_panel_page`: report -> reaction -> hook, or setup -> detail -> emotional landing
- `four_panel_page`: only when the script truly has four distinct beats

Specific rule learned from Squad beyond:

- A page with one line of dialogue and one quiet feeling should not be forced into four panels.
- A large panel with negative space often communicates emotion better than mechanical paneling.

## Silent Panel Intent

Silent panels are not automatically cinematic. They are allowed only when the silence itself does a job.

Allowed silent-panel jobs:

- emotional pause
- meaningful reaction
- visual proof detail
- suspense before a reveal
- transition bridge
- foreshadowing
- payoff
- CTA-readiness reassurance

Bad silent panels:

- two characters merely looking at a laptop with no screen clue
- repeated reaction poses
- generic dashboards or UI cards that do not prove anything
- atmosphere-only panels that do not change the reader's feeling or understanding
- panels that exist only because the page needed visual filling

Before generation, write a `panel_intent_map.json` for each page or internal panel:

- `intent_label`
- `reader_state_delta`
- `previous_next_bridge`
- `visible_text_count`
- `silence_reason` when textless
- `remediation_policy`: `KEEP`, `ADD_LINE`, `ADD_VISUAL_MEANING`, `MERGE`, `DELETE`, or `REFRAME`

After generation, run `silent_panel_intent_audit.json`.

If a silent panel is unclear, prefer one of these fixes:

- add a short natural line or thought bubble inside Image2
- strengthen the visual meaning, such as a glowing screen, object close-up, gaze direction, hand action, or before/after contrast
- merge with a neighboring panel
- delete the panel
- reframe it from generic observation into a specific story beat

## Visible Text Normalization

Keep two layers:

- `script_text`: canonical owner-provided script copy
- `visible_text`: exact reader-facing text to appear in the image

Preserve the owner-provided words, but do not render manuscript notation unless it is intended for readers.

Remove from `visible_text` unless explicitly approved:

- character labels such as `タケル:`, `スタッフA:`
- production labels such as `モノローグ`, `ナレーション`, `コマ`, `P1`
- outer Japanese quote marks used only to mark script dialogue
- brackets and notes used only for production direction

Japanese quotation marks should remain only when they are semantically part of the line, for example when a character quotes a phrase that the reader should see as quoted.

## Prompting Pattern

Prompt pages as:

1. Art direction
2. Character lock
3. Page emotional purpose
4. Page rhythm decision
5. Panel or large-panel staging
6. Visible text with manuscript notation removed
7. Forbidden visible text
8. No post-overlay reminder

Do not phrase every page as `必ず4コマ`.

Better:

> コマ数は固定しない。情報量と感情の拍に合わせる。1セリフ・1感情のページは大ゴマと余白で読ませる。

## Generation Order

Recommended order:

1. Build or confirm N1 and offer gate.
2. Build product/asset/market/RAG evidence.
3. Explore styles as separate images.
4. Let the owner pick a direction.
5. Create character bible.
6. Generate page 1 only.
7. Incorporate owner feedback into abstract rules.
8. Generate first 5 pages.
9. Run OCR and page-craft QA.
10. Continue in batches only after rhythm, text, and character consistency are stable.

## QA Checklist

Before continuing:

- Does the page read as manga, not a poster?
- Is the page rhythm appropriate to the emotional beat?
- Are one-line emotional beats over-fragmented?
- Are information-heavy pages under-staged?
- Does every silent or low-text panel have a visible story job?
- Is any textless panel merely decorative, repeated, or generic laptop-watching?
- Is the visible text readable on phone width?
- Did OCR find extra labels, speaker names, or manuscript quote marks?
- Did character face, age, and outfit family remain stable?
- Did any UI imitate a real product screen too closely?
- Was any persuasive copy added after image generation?

## Squad beyond Specific Learning

The chosen direction evolved toward:

- bright Webtoon advertising manga
- clean anime coloring
- coral, mint, yellow accent curves
- fruit warmth plus abstract SaaS dashboard cards
- Takeru as emotional EC owner
- Misaki as clean, cute OL coach, not gyaru, no glasses required

Important page-craft lessons:

- P3 should be a quiet large-panel beat, not a forced four-panel page.
- Script quotation marks should not automatically appear in the image.
- Feedback like "this quote mark is unnecessary" should update the prompt layer as visible-text normalization, not merely fix one page.
