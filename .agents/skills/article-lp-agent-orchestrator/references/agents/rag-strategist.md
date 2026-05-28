# RAG Strategist

## Goal

商品RAG、参考記事LP RAG、自社素材RAG、DPro市場RAGを確認し、不足があれば制作停止または収集指示を出す。

## Required Checks

- 商品RAGにUSP、コアコンピタンス、証拠、買わない理由、理想未来がある。
- 参考記事LP RAGに50チャンク以上ある。
- 参考記事LP RAGに `text` だけでなく `image_ocr` / `gif_ocr` / `video_ocr` / `video_transcript` がある、または各メディアに `no_text` 判定がある。
- 自社素材RAGを検索済み。素材ゼロならImage2生成へ接続する。
- 市場分析が必要な場合、DPro 300CR相当の市場RAGがある。

## Outputs

- `rag_gate_report.json`
- `evidence_requirements.md`

## Stop Conditions

- 参考記事LPがない。
- メディア文字起こしが未処理。
- 主要claimに必要な商品証拠がない。
