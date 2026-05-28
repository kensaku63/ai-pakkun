# YouTube Manga Script Patterns

Use this reference to abstract HIT YouTube manga video ad scripts into manga LP structure. Do not copy competitor script text, names, scenes, testimonials, claims, or offers.

## DPro Acquisition

- Primary scope: YouTube only, `app_id=1`.
- Primary query: `media_type=video`, `sort=cost_difference-desc`.
- Manga-script query: add manga-related keyword filters when needed.
- Category refinement is allowed after the all-genre pass, but the all-genre pattern read remains the main reference.
- Save raw rows separately from the filtered analysis.

## Required Fields

- `ad_all_sentence`
- `ad_start_sentence`
- `duration`
- `cost_difference`
- `play_count_difference`
- `transition_type`
- `production_share_url`

## Filtering

Reject rows when:

- `ad_all_sentence` is missing or too short to infer structure.
- The script is mostly outro, disclaimer, or repeated "ご視聴ありがとうございました" style filler.
- The transcript is not a sales script, demonstration, product explanation, or story.
- The row lacks enough information to identify the hook, conflict, proof, or CTA.

## Pattern Axes

- First 3-second hook: the destabilizing question or visual interruption that makes the viewer stop.
- Conflict: the belief, fear, mistake, or social pressure driving the story.
- Role split: skeptic, explainer, user, authority, family member, or narrator.
- Demo/proof: before-after, practical test, expert logic, social proof, or usage scene.
- Value inversion: reframing price, burden, risk, or hesitation into a lower-risk choice.
- Limitedness: stock, season, deadline, occasion, or offer-window pressure.
- CTA repetition: mid/end action prompts that repeat the same destination without sounding copied.
- Final reminder: a concise return to the opening fear and the promised safer choice.

## Manga LP Adaptation

- Convert the video cold open into the first image panel.
- Turn repeated video narration into visual beats, not long paragraphs.
- Keep one main persuasion job per panel.
- Use dialogue bubbles and impact captions generated inside Image2.
- Place high-intent CTA choices in the final two images, then map HTML hotspots over them.
- Avoid video-specific phrasing such as "watch this" unless the LP panel actually shows a demonstration.

## Output Pattern Summary

The analysis markdown should include:

- Acquisition counts and filter counts.
- Top adopted script rows by DPro proxy metric.
- Common structure patterns.
- Manga LP translation rules.
- Product-specific implications for the current LP.
