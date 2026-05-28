# Platform And Model Sources

Refresh these sources before production use because ad specs and model availability change.

## Platform Sources

- TikTok creative best practices: https://ads.tiktok.com/help/article/creative-best-practices
- TikTok auction in-feed specs: https://ads.tiktok.com/help/article/video-ads-specifications?redirected=1
- TikTok Video Insights: https://ads.tiktok.com/help/article/video-insights
- Meta Reels ads: https://www.facebook.com/business/ads/facebook-instagram-reels-ads
- Instagram Reel size help: https://www.facebook.com/help/1038071743007909
- YouTube Shorts ads specs: https://support.google.com/google-ads/answer/16041697

## Current Production Heuristics

- Default to 9:16 vertical, 1080x1920, 30fps.
- Put the main proposition in 0-3 seconds.
- Keep a strong hook inside 0-6 seconds.
- Use sound or voiceover, but keep captions readable for sound-off users.
- Keep key text and CTA inside platform safe zones.
- Use multiple meaningfully different creative angles, not minor copy variants.
- Refresh creatives when delivery or new-user acquisition trends decline.

## OpenAI Media Sources

- Sora Video API: https://platform.openai.com/docs/guides/video-generation/
- Sora 2 model page: https://platform.openai.com/docs/models/sora-2/
- GPT Image docs: https://platform.openai.com/docs/guides/image-generation

## Model Policy

- Keep model ids configurable in `templates.yaml` or local environment config.
- Do not hardcode dated media model ids in production scripts.
- Treat Sora output as scene asset or B-roll unless the user explicitly accepts full AI video risk.
- Render all important text, CTA, subtitles, and compliance disclaimers deterministically in Remotion.
- For image/video generation, record prompt, model, source evidence, file path, and generation job id in `generated_assets_manifest.json`.
