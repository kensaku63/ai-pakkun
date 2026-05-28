# creative_asset schema

Use this reference when preparing owned assets for Marketing Agentic RAG OS ingestion.

## Required metadata

- `asset_type`: logo, badge, product_image, video_ad, banner, testimonial, authority, comparison, pdf, document, other
- `usage_hint`: how the asset should be reused in LP/article LP/video/banner production
- `reuse_permission`: owned, official, licensed, unknown, generated
- `source_locator`: original file path, URL, Squad beyond identifier, or owner-provided folder locator
- `best_for`: sales-writing blocks where this asset is useful

## Recommended modalities

- `asset_description`: human/agent-written description of the asset
- `image_ocr`: text read from an image or PDF page
- `gif_ocr`: text read from sampled GIF frames
- `video_ocr`: on-screen text read from sampled video frames
- `video_transcript`: subtitles, narration, or audio transcription

## Coverage rules

- A media asset is ready only when every visible text source has OCR/transcript, or when the asset is explicitly marked `no_text`.
- Missing OCR/transcript must be recorded as `needs_ocr_or_transcript`.
- Text inside images, GIFs, and videos is sales copy, not decoration. Treat it as part of the same sales sequence as nearby body text.

## RAG OS ingestion

Use one source per asset when possible:

```bash
uv run marag ingest_sources \
  --project-id <project> \
  --product-id <product> \
  --path source/owned_assets/rag_inputs/<asset>.md \
  --domain creative_asset \
  --modality asset_description \
  --metadata-path source/owned_assets/rag_inputs/<asset>.metadata.json
```

For OCR/transcript JSON produced by a vision/transcription pipeline, ingest with the matching modality:

```bash
uv run marag ingest_sources \
  --project-id <project> \
  --product-id <product> \
  --path source/owned_assets/<asset>_ocr.json \
  --domain creative_asset
```
