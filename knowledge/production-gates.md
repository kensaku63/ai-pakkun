# Production Gates

## Secret Safety

`.env`、APIキー、token、credential、顧客情報、token付きURLは、repo・memory・knowledge・成果物・チャット本文に残さない。必要な値は `environment.yaml` に env 名だけを宣言し、値はローカルの env provider から注入する。

## Evidence Boundary

DPro、競合LP、公開広告、参考記事は `market_observation` として扱う。CVR、売上、利益、No.1、owned outcome の証明にはしない。ユーザー自身の配信実績や承認済み成果だけを `owned_outcome` として扱う。

## Production Preflight

本番LP、記事LP、漫画LP、バナー、短尺広告では、N1、offer、証拠範囲、禁止claim、外部API/MCP availability を確認してから制作する。Image2、Gemini OCR、real embeddings、DPro MCP が必須の作業で不足がある場合は完了扱いにしない。

## Image2 Static Creative Rule

LP、記事LP、漫画LP、バナーの重要コピー、CTA、speech bubble、claim text、ブランド要素は Image2 生成物の中に入れる。生成後のHTML/CSS/Pillow/SVG等による売り文句の後載せで救済しない。
