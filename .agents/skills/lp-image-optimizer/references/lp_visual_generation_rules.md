# LP Visual Generation Rules

## Default For New LP Variants

When a user asks for a strengthened B LP, new LP variant, or visual upgrade, treat the LP as Image2-first when visuals are a major persuasion surface.

- Generate original section visuals with Image2 instead of directly reusing A LP images.
- Use existing LP images only as RAG/OCR/reference structure unless the user explicitly requests reuse.
- Keep the B LP visually distinct while preserving the product's evidence and claim guardrails.

## Controlled C LP Default

The default LP method is the abstracted AIデモエージェント C LP method, with brand governance added.

- Build the LP as one connected sales talk, not as independent explanation cards.
- Use about 20 smartphone-vertical Image2 images as the primary persuasion surface.
- Each image must include `opening_bridge`, `main_message`, `proof_visual_role`, `closing_hook`, `emotion`, and `rhythm`.
- The previous image should create a reason to read the next one. The next image should answer or develop that reason.
- The topic order must also be coherent. Finish the primary N1 decision path before optional secondary branches such as corporate, bulk, seasonal, or partner use cases.
- `opening_bridge` is prompt context only. It must not be rendered as visible image text.
- HTML should be mostly an image stack plus transparent CTA hotspots. Do not move the main sales writing into HTML cards or explanatory text.
- Keep C's bold claim, emotional acceleration, copy rhythm variety, and image/copy unity. Add brand collision QA, forbidden-claim QA, official-source boundaries, and logo/mascot governance.
- A visually safe but flat LP that loses the C-style sales talk is a regression and must be blocked.

Required continuity artifacts:

- `controlled_c_continuity_map.json`
- `emotion_curve.json`
- `copy_rhythm_map.json`
- `sales_power_regression_qa.json`
- `sales_atom_order_report.json`
- `sales_writing_coherence_report.json`
- `sales_writing_refinement_plan.json`
- `ocr_text_by_section.json`
- `copy_duplication_report.json`

## Sales Atom Order Gate

Every Controlled C LP must validate that the image stack feels like one conversation, not just a valid list of adjacent hooks.

- Define the primary N1 path first: problem awareness, belief shift, selection logic, usage imagination, objection cleanup, recipient sorting, and CTA.
- Put optional branches such as法人/大口, seasonal campaigns, partner use, or advanced features after the primary CTA or mark them as a clearly handed-off branch.
- Keep branch problem and branch solution contiguous. Do not return from a branch to basic objections, recipient sorting, or education.
- The final CTA must close all branches.
- If the visual order feels like two LPs stitched together, create `sales_atom_order_report.json`, refine the display order, and regenerate any sections whose `closing_hook` no longer matches the next image.

Required order artifacts:

- `sales_atom_order_report.json`
- `sales_atom_order_reflow_report.md`

## Sales Writing Coherence Gate

Every Image2-led LP must be read back from OCR as one sales script. Copy dedup only catches repeated lines; it does not catch weak handoffs.

- Transcribe every final image into `image_ocr_full_transcript.md`.
- Check every adjacent pair for `previous claim -> next development`, not only matching hooks.
- Block section-role drift, such as a budget section returning to purpose selection, or a first view explaining later sections in advance.
- Block generated typos in CTA copy, unrelated brand words, unsupported product labels, and microcopy that distracts from the intended belief shift.
- If a section fails, create `sales_writing_refinement_plan.json` and regenerate the image section instead of patching the argument with HTML text.
- Treat `image_ocr_full_transcript.md` as a derived artifact from the latest OCR, not a hand-maintained note. Regeneration scripts must refresh it immediately after `ocr_text_by_section.json`; sales reviews are invalid if they read an older transcript.

Required coherence artifacts:

- `image_ocr_full_transcript.md`
- `sales_writing_coherence_report.json`
- `sales_writing_coherence_report.md`
- `sales_writing_refinement_plan.json`

## Gemini Sales Review Routing

When Gemini 3.1 Pro Preview is requested as the final sales-writing judge, do not silently replace it with a weaker model.

- First try realtime `gemini-3.1-pro-preview` with the correct project key and, when available, `service_tier=priority`.
- If realtime 3.1 Pro returns high-demand/503 errors, submit the final judge request through Gemini Batch API and keep production blocked until the batch result returns.
- Use `gemini-3-flash-preview` with `service_tier=priority` only as a realtime provisional judge. It can guide regeneration, but it cannot mark the LP production ready.
- Keep output budgets practical for provisional realtime judges. For long OCR sales reviews, prefer `maxOutputTokens=16000` before escalating to Batch.
- Record the accepted route, model, service tier, batch id, and final/provisional eligibility in `gemini_review_operating_policy.json`.
- When any image is regenerated after a Batch final judge was submitted, supersede that batch and submit a new one against the refreshed transcript. Never use a Batch result for a different image/OCR version as final approval.

Required Gemini review artifacts:

- `gemini_review_operating_policy.json`
- `gemini_31_pro_root_cause_report.json` when realtime 3.1 Pro fails
- `gemini_31_pro_batch_review_job.json` and `gemini_31_pro_batch_review_status.json` when Batch is used
- `gemini_31_pro_sales_psychology_feedback.json` before production approval if 3.1 Pro was required as final judge

## Official Asset Governance Gate

For product, brand, ecommerce, venue, or service LPs, run an official asset relevance gate before final approval.

- Crawl official pages by page type: top, about/service, product/collection, guide/FAQ, packaging/noshi, catalog/corporate, and any user-specified official pages.
- Build `official_asset_inventory.json` with `source_page_url`, `local_path`, dimensions, asset category, `usage_class`, target sections, use reason, and reject reason.
- Classify every candidate into exactly one of: `image2_reference`, `rag_only`, `rejected`.
- `image2_reference` is reserved for assets whose officialness improves conversion or trust as API reference input: brand feel, product proof, packaging/noshi proof, catalog/card proof, authority badges that are verifiably official.
- Reject dated coupons, seasonal banners, discount images, low-resolution brand-name images, unclear rights, and any asset that fights the image-internal headline or CTA.
- "Using no asset" can be the correct decision. Record that judgment instead of forcing a weak visual into the LP.
- Do not paste official assets on top of generated images. Final LP images should be single Image2 outputs, not visible image-on-image composites.

Required official asset artifacts:

- `official_asset_inventory.json`
- `official_asset_usage_audit.json`
- `owned_asset_decision.json`
- `reference_asset_usage_report.json`
- `no_image_overlay_report.json`

## Copy Dedup Gate

Every Image2-led LP must OCR final images and reject repeated sales lines before completion.

- Save OCR output per section to `ocr_text_by_section.json`.
- Block repeated visible sentences inside the same image.
- Block same or near-same visible sentences across adjacent images.
- Block any visible rendering of `opening_bridge`; it is context only.
- When a duplicate appears, create `copy_refinement_plan.json` and `copy_refinement_prompt_pack.json`, then regenerate only the affected sections.
- Use strict default detection: normalized Japanese text length at least 10 characters and similarity at least 0.86.

Required copy dedup artifacts:

- `copy_duplication_report.json`
- `copy_refinement_plan.json`
- `copy_refinement_prompt_pack.json`
- `copy_dedup_retry_manifest.json`

## Required Image Manifest

Every Image2-led LP must include an image manifest near the LP deliverable.

Required fields:

- section role
- generated/raw path
- optimized path
- usage selector or section id
- exact copy requested in the prompt
- evidence or claim scope
- forbidden claims
- quality notes when generated text is imperfect

## Prompt Rules

Each prompt should stay at 10 items or fewer and include:

- use case and section role
- brand rule or brand avoidance rule
- continuity goal
- N1 and concept
- opening bridge from previous image
- main visible message
- proof / visual role
- closing hook to next image
- emotion and rhythm
- avoid list

Default avoid list:

- No.1 claims
- outcome guarantees
- fabricated results
- unconfirmed price
- unconfirmed event dates
- treating DPro cost/cost_difference as performance proof
- real logos unless explicitly owned and reusable
- visible image-on-image compositing unless the user explicitly requests it as an exception
- visible opening bridge text
- same-meaning top/bottom echo of the same sentence

## Optimization And QA

- Run generated images through the `lp-image-optimizer` policy before final HTML QA.
- FV, CTA, and text-heavy diagrams should keep higher quality than decoration.
- For image-stack LP coding, do not leave the PC layout at a narrow mobile mock width. Default the desktop LP rail to about `720px` wide while keeping mobile at `100vw` with no horizontal scroll. If a different width is chosen, record the reason in QA.
- Reject or regenerate images when core Japanese text is unreadable or when forbidden claims appear.
- Do not rescue the main sales copy with HTML explanation. If small generated microcopy is imperfect but the main message is usable, record the issue in the manifest; if the main message fails, regenerate the section.
- Confirm desktop/mobile display, no horizontal scroll, no broken image references, and no direct A LP image references in the B LP HTML.
- Confirm `no_image_overlay_report.json` passes when official assets were used as Image2 reference inputs.
- Confirm `copy_duplication_report.json` passes before declaring production ready.
