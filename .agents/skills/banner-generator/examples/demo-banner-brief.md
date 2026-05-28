# 抽象化の起点 — demo_offer「デモ診断オファー」正方形広告

このファイルは **教材**。`required_slots` 全充足の filled brief サンプルを置き、Skill のテンプレ抽象化が「実際のサンプル」をどう削り出したかを可視化する。回帰テスト基準でもある。

**重要**: 教材は `knowledge/micro/banner-elements/` への書き戻し対象**外**（`templates.yaml: knowledge_writeback.enabled_when: project_is_real_client`）。実案件で稼働させた時のみ書き戻される。

## 元サンプル（オーナー提供原文）

```
案件: デモ診断オファー
URL: https://example-offer.test/lp-diagnose-form/
媒体: 正方形広告
キービジュアル: ボロい家から、マジで良い家になるライフチェンジ感
刺さる本能: 不安を今すぐ消したい
コンセプト: 30秒で白黒
キャッチコピー: 買えるか、買えないか、30秒で、白黒つけよう。
サブコピー: 9問でわかる、家買えるか診断。 / 30秒で結果を見る →
ペルソナ: 28〜40歳, 独身/カップル/結婚前後, 都内会社員, 年収450〜800万,
         貯金100〜300万, 家賃8〜15万/更新で上昇,
         心理「マイホーム＝結婚後」「自分は買えない」,
         本音「賃貸もったいない」「気になるけど無理だろう」
パターン数: 4
```

## Filled brief（`required_slots` 全充足の正規形）

```yaml
project_name: demo_offer-rikou-no-ie-shindan
lp_url: https://example-offer.test/lp-diagnose-form/
media_format: square_1x1

instinct_trigger: 不安を今すぐ消したい

benefit_key_visual: 不安が一瞬で答えに変わる

concept_one_line: 30秒で白黒

catch_copy: 買えるか、買えないか、30秒で、白黒つけよう。

sub_copies:
  - 9問でわかる、家買えるか診断。
  - 30秒で結果を見る →

cta_label: 30秒で結果を見る

persona:
  age_range: 28〜40歳
  life_stage: 独身 / カップル / 結婚前後
  occupation: 都内会社員
  income: 年収450〜800万円
  savings: 貯金100〜300万円
  current_pain: 都内家賃8〜15万円が更新ごとに上昇する体感
  hidden_truth: 「賃貸の家賃もったいない…」「気になるけど無理だろう」
  psychological_lock: 「マイホーム＝結婚後・家族ができてから」固定観念 / 「自分は買えない」決めつけ思考停止

pattern_count_n: 4

# hook_assignments は compose_prompts.py が機械選定。期待値は下記のいずれか
hook_assignments_expected:
  - [nihou_tairitsu, sokuji_ketsudan, mirai_jokei, motai_nai]
  - [kimetsuke, suuji_hansyou, jikan_attou, mirai_jokei]
```

## 抽象化の対応表（サンプル原文 → required_slots）

| 原文の行 | 入った slot | 抽象化メモ |
|---|---|---|
| 案件: デモ診断オファー | `project_name` | 任意の案件名を受ける |
| URL: ... | `lp_url` | 任意のLPを受ける |
| 媒体: 正方形広告 | `media_format` (=square_1x1) | enum で他媒体に展開可能 |
| 刺さる本能: 不安を今すぐ消したい | `instinct_trigger` | N1の本能的なクリック欲求として保持 |
| キービジュアル: ボロい家→マジで良い家のライフチェンジ感 | `benefit_key_visual` | ベネフィットを一瞬で感じる絵の核へ圧縮 |
| コンセプト: 30秒で白黒 | `concept_one_line` | 15字以下の広告コンセプトとして汎用化 |
| キャッチコピー: 買えるか、買えないか、30秒で、白黒つけよう。 | `catch_copy` | 需要度/Only1性/記憶残存性/USP活用度で採用 |
| サブコピー2行 | `sub_copies` | 1つは CTA 形を含む規律 |
| 30秒で結果を見る → | `cta_label` | CTA 文言として独立 |
| ペルソナ詳細 | `persona` (8 sub_keys) | 構造化、最重要 |
| パターン数: 4 | `pattern_count_n` | int 1〜8 |
| （暗黙）4案を別角度で | `hook_assignments` | hook_taxonomy から機械選定 |

## このサンプルから抽出される「フック設計の知恵」

ペルソナの `hidden_truth` と `psychological_lock` を見ると、4つの心理ベクトルが見つかる:

1. **賃貸もったいない** → `motai_nai`（経済） / `jikan_attou`（経済）
2. **気になるけど無理だろう** → `kimetsuke`（心理） / `kankaku_kyoyu`（関係）
3. **マイホーム＝結婚後固定観念** → `gyaku_setteki`（心理） / `kinshi_kaijo`（心理）
4. **自分は買えない決めつけ** → `kimetsuke`（心理） / `suuji_hansyou`（知識）

コンセプト「30秒で白黒」自体が `sokuji_ketsudan`（時間） + `nihou_tairitsu`（知識）を内包。

→ N=4 として推奨される組み合わせは:
- **採用 A**: `nihou_tairitsu`（知識）/ `sokuji_ketsudan`（時間）/ `mirai_jokei`（時間）/ `motai_nai`（経済）— ※連続dimension禁止違反候補（時間→時間）。並びを `nihou → sokuji → motai → mirai` に変えてOK
- **採用 B**: `kimetsuke`（心理）/ `suuji_hansyou`（知識）/ `jikan_attou`（経済）/ `mirai_jokei`（時間）— 4次元カバー、安全

## 4案の構図イメージ（採用 B 想定）

| pattern | hook | dimension | キャッチ案 | 画 |
|---|---|---|---|---|
| 1 | kimetsuke | 心理 | 「自分には無理」を、9問で答えに変える。 | 鏡の前で迷う本人、その向こうに開いた家のドア |
| 2 | suuji_hansyou | 知識 | 年収450万でも、買えてる人がいる。 | 大きな数字「○○%」と本人の小さな後ろ姿 |
| 3 | jikan_attou | 経済 | 更新ごとに上がる家賃、いつまで払う？ | 領収書が積み上がるカレンダー、家賃額が増える |
| 4 | mirai_jokei | 時間 | 朝、自分のキッチンから始まる一杯。 | 光の差すキッチンに立つ本人、コーヒーの湯気 |

すべての案で `cta_label: 30秒で結果を見る` を画下部に統一配置。
