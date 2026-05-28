# Gemini Manga LP Feedback Prompt Contract

## Review Intent

The feedback prompt is not for casual impressions. It asks Gemini to act as both a marketing strategist and a manga script editor for a manga LP whose job is to change the N1's belief, keep the reader moving page by page, educate the reader about the product through drama, and increase CTA readiness.

When the owner asks for a next-session handoff, versioned brush-up, or startup prompt, the prompt is also an execution bridge. It must let the next agent start from RAG, summon the right wall-bounce roles, define the next version directory, and carry the manga LP through story refinement, CTA flow, and any requested follow-on creative hypotheses without relying on hidden chat context.

## Must Communicate

- Who the N1 is and what they currently believe.
- Why the current belief blocks conversion.
- What new cognition the manga must create.
- What the product/offer is and what action the CTA asks for.
- What is fact, market observation, creative hypothesis, assumption, and missing information.
- What every page and major line is supposed to do.
- What the logline or opening promise creates as curiosity.
- What makes the protagonist memorable, flawed, active, and worth following.
- What makes the guide character more than a lecturer.
- Which lines carry character, emotion, comedy, persuasion, product education, and page-turn momentum.
- Which scene transitions should be visible to the owner: present, flashback, pinch event, mentor scene, product encounter, realization, future loop, CTA.
- Which previous-version sources and RAG directories should be treated as the source of truth.
- Which next-version artifacts must be produced before Image2 generation or HTML edits.

## Must Ask Gemini To Judge

- Is the N1 specific enough, or still persona-like?
- Does the first act make the N1 feel seen before explaining the offer?
- Does the story start with the right promise: immediate pain, mysterious future, or another hook fitting the product?
- Is the protagonist pressured by a concrete event, not just passively worried?
- Does the protagonist have a usable contradiction, such as stylish outside but anxious inside, loving but self-blaming, or cool in public but panicking alone?
- Does the new cognition become concrete, ownable, and emotionally meaningful?
- Does the story show the product mechanism instead of listing features?
- Does the dialogue sound like characters under pressure, not a brochure?
- Does each page use the right rhythm: usually 2-3 rallies, with one-line pages saved for strong punches or quotes?
- Are scene transitions and page turns clear enough for Image2 manga production?
- Is the guide character charming and specific, or just a teacher with a costume?
- Are jokes, pauses, reveals, reversals, callbacks, and big emotional lines doing story work?
- Does every scene dramatize the idea instead of becoming a lesson transcript?
- Does each page move one belief, objection, proof need, or CTA resistance?
- Are there unsupported claims, risky claims, or missing conditions?
- Which exact lines should be cut, sharpened, made funnier, made more character-specific, made safer, or regenerated?
- If this is a versioned finish prompt, does it clearly separate previous version, next version, RAG search plan, wall-bounce roles, CTA continuation, and requested follow-up creative work?
- For demo_offer/rent/video-book reviews only: does the script keep the primary CV as LINE receipt of the free video book, avoid turning the story into home purchase or meeting booking, and use `動画だけ見て終わってOK。相談は希望者だけ。` instead of unsupported no-contact guarantees?

## Required Output Shape

1. Overall verdict: PASS / REVIEW / BLOCKED
2. Strategy diagnosis
3. Manga entertainment diagnosis
4. N1/new-cognition diagnosis
5. Product education diagnosis
6. Character, scene transition, and foreshadowing diagnosis
7. Page-by-page review
8. Dialogue review as the most important section
9. Sales-writing progression review
10. Claim/safety/missing-info review
11. Top rewrite priorities
12. Suggested next prompt for script regeneration
13. Versioned next-session startup prompt only when requested
