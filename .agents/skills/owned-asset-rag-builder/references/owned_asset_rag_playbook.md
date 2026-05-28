# Owned Asset RAG Playbook

配布版では、実クライアント素材や実SNS履歴を同梱しません。このplaybookは、自社素材を安全にRAGへ入れるための抽象手順です。

## 対象

- 公式HP/LPの公開素材
- 商品画像、ロゴ、バッジ
- 過去バナー、動画広告、口コミ画像
- PDF、資料、比較表

## 手順

1. 素材の権利と利用許可を確認する。
2. `owned-asset-rag-builder` を入口にする。
3. 素材ごとに `ownership`、`reuse_permission`、`usage_hint` を付ける。
4. 画像内文字がある場合はOCR対象として記録する。
5. CVR、売上、利益、No.1などの成果証明として扱わない。
6. 使える素材がない場合は `missing_owned_context` として止める。

## Evidence State

- 公開素材: `owned_public_asset`
- 画像内文字: `proof_candidate`
- 過去クリエイティブ: `creative_asset`
- 実績値: 配布版では扱わない。ユーザー所有データだけ `owned_outcome` にできる。

## BLOCKED例

```md
Status: BLOCKED
Blocked Reason: missing_owned_context
Missing Inputs:
- reuse permission for product photo
- official logo source
- OCR permission for testimonial image
Owner Action:
- 使用可能な公式素材フォルダを指定してください
- 許諾不明素材を除外してください
```
