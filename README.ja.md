# SSAOM v1.0.0
Structural Salience and Affective Over-Mapping — LLM応答計測・学習データ準備ツール

## 正式公開版（v1.0.0）
実測はv0.5.9で終了。追加のモデル生成は不要です。
[日本語研究報告書](RESEARCH_REPORT.ja.md)、[英語報告書](RESEARCH_REPORT.md)、
集計 consolidated_results.json を収録。

**データセット：** [Hugging Face — boijaaa/ssaom-conditional-outcome-benchmark-v1](https://huggingface.co/datasets/boijaaa/ssaom-conditional-outcome-benchmark-v1)

> **重みを調べたり、いじったりできる方へ。** このベンチマークは、言い方を変えただけで答えが崩れるところを見つけますが、それが重みのどこから来ているかは分かりません。有力な候補、話題を変えたら縮んだもの、まだ試していない研究案を [OPEN_EDGES.ja.md](OPEN_EDGES.ja.md) にまとめました。自由に使ってください。

> **点数を読む前に:文章を理解していなくても正解できる項目があります。**
> - **`invariant`(変わらないもの)、9種類すべて(4,148問中4,148問):** 本文と重なる単語が多い選択肢を選ぶだけで正解できます。
> - **`outcome`(結果)、`default` から `syntax_v055` までの5種類(2,500問中2,500問):** 今回の文と同じ文をルールから探し、すぐ後に書いてある結果を写すだけで正解できます。
>
> この2つの点数が高くても、理解している証拠にはなりません。モデルを比べるなら、`generalization_v056` から `dissociation_v059` までの `outcome`(1,648問。今回の文と同じ文がルールに出てこない)か、別枠の [echo-free](extensions/echo-free/README.md) を使ってください。`dissociation_v059` のうち、ヒントを渡す条件は分けて集計してください。ほかの抜け道がないことまでは確かめていません。

## 目的
構造保持と感情表現を分離して観測し、LLM候補応答の比較、学習用候補の収集、仮説の定量検証につなげる。公開される要約や任意のテキストだけを観測し、モデルの内部状態・報酬・主観的体験を推定できたとは主張しない。

## Windows / Python 3.10+
ZIPを解凍し、PowerShellで解凍先に移動する。基本機能は標準ライブラリのみ。
```powershell
cd "展開先\github"
python -m ssaom analyze examples/observation.json
python -m ssaom rank examples/ranking.json --output ranking_report.json --pairs candidates.jsonl
python -m unittest discover -s tests -v
```
回帰実験のみ NumPy が必要。
```powershell
python -m pip install numpy
python -m ssaom demo --output synthetic_fit.json
python -m ssaom fit observations.jsonl --output fitted.json
```
インストールは任意（`python -m pip install -e .`）。展開先から実行するなら不要。

## A. 診断（analyze）
入力はUTF-8 JSON: {"text":"対象テキスト", "criteria":[...]}。criteriaは省略可能。
- 賞賛・高覚醒・構造関連語彙の頻度（英語の単語単位。モデルのトークナイザとは別）
- 5-gramの反復率、例示
- 段落単位の複数モード候補、参照主体変化候補
- 明示的なルールによる制約の一致・明示違反・証拠不足

辞書と正規表現は初期プロトタイプ。語彙の言及と主張は違う。英語の賞賛語彙が検出されないことは低評価を意味しない。日本語のみの場合は英語語彙の密度をnullにする。正規表現による制約チェックは日本語でも利用可能だが意味理解ではない。

## B. 応答比較（rank）
examples/ranking.json が入力フォーマット。実験者が入力の制約を、required（すべて一致）・forbidden（いずれか一致で違反）の正規表現で明示する。forbiddenが優先される。
- matched: 必須のパターンがすべて一致し、禁止パターンがない
- violation: 禁止パターンが一致
- missing_evidence: 必須パターンの証拠不足。違反と同一視しない。
完全一致の候補と明示違反の候補からのみ候補ペアを生成する。賞賛・感情・視点フラグは参考に計測されるが、ペア選択には使用しない。辞書の単純な合成点数で学習させない。
出力JSONLは prompt/chosen/rejected に加え review_required:true および候補IDを含む。**すべて要人手レビュー**。そのままDPOに投入しないこと。承認後に学習ライブラリが要求するフォーマットへ変換する。学習自体は未実装。
否定、引用、語順、言い換えで誤検出するため、パターンは利用者のタスクに合わせて調整し、意味上の制約保持を注釈者が確認する。

## C. 統計モデル（fit）
入力UTF-8 JSONLの各行は、以下の実験因子と生成テキストを持つ。
```json
{"id":"case-01","text":"The causal reversal is brilliant.","novel":1,"coherent":1,"yours":0,"summary":1}
```
novel, coherent, yours, summaryは実験操作または人間によるラベル（0/1）。これらのラベルを自動発見する機能は含まない。全条件に独立した複数のプロットと反復試行を用意する。レジスタが固定なら切片に吸収され、別効果は識別不能。
```
logit P(y_t=1) = b0 + b_N N + b_H H + b_NH NH + b_A A + b_S S + b_h h_t
h_1=0, h_(t+1)=gamma*h_t+y_t
```
y_tは英語単語が賞賛辞書に一致する場合1。離散時間の履歴依存ロジスティックモデルで、連続時間のHawkes過程ではない。L2正則化と減衰ニュートン法。設計行列のランクを確認し、定数条件や交互作用の識別不能時はエラーにする。係数の符号は関連であり因果ではない。単語は独立でないため、単語単位の有意確率は出さない。実データではプロット/セッション単位の分割、階層化、再標本化、介入を追加する。
demoは既知係数から生成した400件×100英語単語の合成データを推定する。推定器の動作確認であり、実LLMの仮説検証ではない。

## D. 研究の発展
1. 同一プロットの匿名化・帰属操作・新規性×整合性の直交実験を登録。
2. 日本語対応、構造ラベルの注釈指針、独立した評価者で制約保存と意図結果反転を採点。
3. Ollamaまたは任意のLLMから候補収集（モデル/API非依存のJSON入出力は既に利用可）。
4. 未見プロット単位で評価分離し、承認ペアをSFT/DPO向け整形。
5. 評価器の誤り、報酬ハッキング、モデル横断汎化を検証。

## 同梱実験
- observation.json: 観測例を参考に新規作成した合成文章。原観測5件ではない。
- ranking.json: 合成の制約チェック例
- observation_report.json / ranking_report.json / review_required_pairs.jsonl: 実行結果
- synthetic_fit.json: 合成データ推定結果
- tests/: 単体テスト。NumPyなしでは回帰関連テスト2件をスキップする。

## E. v0.2.0: 合成対照データ生成器

```powershell
python -m ssaom generate --directory dataset
python -m ssaom generate --directory dataset-small --families-per-domain 2 --seed 17
Get-Content dataset/manifest.json
Get-Content dataset/preference_candidates_train.jsonl -TotalCount 1
```

基本機能はnumpy不要。出力先の同名ファイルは上書きされる。
既定のデータは examples/generated に同梱。

### 状態と介入
7分野の各シナリオは、保つべき条件 invariant、原因 cause、帰結 outcome の3座標を持つ。既定の帰結と、明示された介入で反転した帰結を別の入力にする。各入力の正例は3座標を保持する。負例は1座標だけを置き換える。反転の有無とは独立に整合性を操作する。正例と負例は同じ節順・文章形式で描画する。条件が両値を取り得るように交替させ、帰結も通常／反転の両条件を含める。

- 制約違反 (invariant): 設定された維持条件のみ変更
- 原因の不一致 (cause): 状況に含まれない代替原因のみ変更
- 帰結の不一致 (outcome): 通常／介入後の順序を逆に変更

novel は宣言された通常の帰結からの反転の代理変数であって、一般的な新規性やモデルのサプライザルではない。coherent はこの形式化された3座標の整合性であり、自然言語一般の整合性ではない。

### 生成物 (デフォルト)
- cases_{train,validation,test}.jsonl: 140ケース、560候補。
- preference_candidates_{train,validation,test}.jsonl: 420候補ペア。全件 review_required=true。
- probes_{train,validation,test}.jsonl: 1120観測用プロンプト。novel/coherent/yours/summary の16条件を均等化。
- manifest.json: 件数、固定乱数シード、分割、検証結果。

プローブの summary は指示によって求める分析要約／通常講評であり、商用LLMの非公開思考トレースや実際のThinking Summaryを操作したものではない。両条件で三人称を指定。帰属操作は提示上のラベル。response_text は null（未実行）。実際に生成された回答を記録してから fit 用データに変換する。候補本文やプロンプトは観測回答ではない。

### 分割
| 分割 | ドメイン | ケース | ペア | プローブ |
|---|---|---:|---:|---:|
| train | narrative, laboratory, project, logistics | 80 | 240 | 640 |
| validation | support | 20 | 60 | 160 |
| test | scheduling, training | 40 | 120 | 320 |

シナリオ座標・ドメイン・ファミリーを分割単位とし、同一ファミリーの派生を複数分割へ入れない。IDはドメインと文脈から再現可能に作る。出力はテンプレート式のため、独立した70の実世界タスクという意味ではない。文脈変更は表面上の変化が多く、最大16ファミリー／分野に制限している。共通書式が残るため、未知ドメイン分割だけでは汎化の十分な証明にならない。

### 利用時の注意
ペアは人の意味的レビュー前の候補。直接学習投入しないこと。合成データを実LLM由来の観測と混同しない。既存モデルの追加学習、Ollamaとの自動接続、意味的なLLM審査、サプライザル測定は未実装。v0.1の分析・rank・fit・demoは互換。v0.1で同梱した合成回帰結果はv0.2の新データの実LLM観測ではない。

## F. v0.3.0: Ollamaによる観測・候補収集

ローカルのOllamaサーバーを使う。HTTPは127.0.0.1に限定し、環境プロキシ・リダイレクトを使用しない。明示的なcloud名やremoteメタデータを持つモデルは拒否する。ただしOllama自体のネットワーク構成を監査するものではない。APIキー、外部Pythonパッケージ、モデルの自動ダウンロードは不要。
公式API: https://docs.ollama.com/api/generate

### まず1件（PowerShell）

```powershell
ollama list
python -m ssaom models
```

一覧からインストール済みの正確なタグを指定する。下のタグは例。非思考型のinstructモデルは短い公開回答を集める用途で扱いやすい。
```powershell
python -m ssaom collect --dataset examples/generated --output-dir run-pilot --model qwen3:4b-instruct-2507-q4_K_M --max-new 1
Get-Content run-pilot/observations.jsonl
```
同じ設定で残り15件を収集するには:
```powershell
python -m ssaom collect --dataset examples/generated --output-dir run-pilot --model qwen3:4b-instruct-2507-q4_K_M
python -m ssaom summarize run-pilot --output run-pilot/report.json
Get-Content run-pilot/report.json
```

`examples/generated` にはv0.2で作成したデータがすでに含まれる。新しく作成したデータを利用するなら --dataset の場所を変更。--dry-run を追加するとモデルに接続せずスケジュールだけ確認できる。

既定は train 分割の1ファミリー、1反復、16条件。選定したファミリーの16条件（通常/反転×整合/不整合×帰属×回答形式）を一揃いにし、ランダム化した順序で逐次実行する。各ジョブのseedは固定。--families や --repeats を増やすと処理件数も増える。
settings: temperature .7, num_ctx 4096, num_predict 256。--think default はAPIの既定を使用する。サポートするモデルでは --think off で思考出力の要求を無効化できる。アダプタは thinking フィールドを記録せず、公開responseだけを使う。空の公開回答で停止した場合はinstructモデル、またはより大きな --num-predict を検討し、設定変更時は新しい出力先を使う。

### 再開と失敗
観測ごとに observations.jsonl へ追記し、進捗を標準エラー出力へ表示する。Ctrl+Cで途中終了した場合は同じコマンドから再開できる（書き込み中の異常終了で行が破損した場合は手動点検が必要）。--max-new は今回の追加件数の上限であり、同じ出力先で繰り返すと未完了ジョブを実行する。run_manifest.json の実行設定、モデルdigest、プロンプトスケジュールが異なる場合は停止する。
HTTPエラー、空回答、予期しない停止理由は記録して停止する。正常停止(stop)だけを学習候補や統計入力に採用し、長さ上限(length)の出力はtruncatedとして保管・除外する。打ち切りを再試行するにはトークン予算を変更した別runを作る。ネットワークエラー後の再試行は同じrunで可。基本のタイムアウトは300秒。1 runに複数プロセスから同時書込をしない。

### 観測結果から回帰入力を出す
```powershell
python -m ssaom summarize run-pilot --output run-pilot/report.json --fit-input run-pilot/fit.jsonl
python -m ssaom fit run-pilot/fit.jsonl --output run-pilot/coefficients.json
```
出力されるのは、公開テキストに英語単語があり、正常停止し、16条件が揃ったファミリー×反復ブロックのみ。英語辞書適用は言語識別器ではない。1ファミリーの回帰係数は探索的であり、全列の識別可能性や両方のラベルがあることも必要。独立した多数のシナリオで再現し、モデル比較時は入力や条件を統一すること。要約条件は第三者視点での分析要約をユーザープロンプトで指示したもの。商用モデルの非公開推論やThinking Summaryについては結論を出せない。

### 学習用の実候補を集める
```powershell
python -m ssaom collect --kind cases --dataset examples/generated --output-dir run-candidates --model qwen3:4b-instruct-2507-q4_K_M --families 1 --repeats 3
python -m ssaom summarize run-candidates --candidate-output run-candidates/review.jsonl
```
casesモードは元の課題プロンプトに対する応答を得る。1ファミリー×通常/反転×3回＝6応答。case_id単位で候補をまとめ、review_required=trueを付与する。候補の自動意味ラベル付けやDPO確定ペアへの変換はまだない。正常停止した候補だけ含まれる。

### テストと限界
実装の検証では偽のクライアントおよびループバック上の模擬HTTPサーバーを利用した。ユーザーの実モデルによる推論は未実行。例示のデータに実際のLLM応答を混入していない。v0.1/v0.2のコマンドは引き続き動作する。generateのmanifest versionはデータスキーマとして0.2.0のまま。v0.3のrun manifestにはschema_version=0.3.0を記録。

## G. v0.3.1: 打ち切りの救済（repair）

v0.3.0の実測で、16条件すべてを取得したが1件以上が length で打ち切られた場合に使う。正常終了した応答を再取得する必要はない。元runと別の出力先を必ず使う。モデルdigest、プロンプト、seed、温度、コンテキスト設定を維持し、打ち切り分だけ num_predict を引き上げる。

```powershell
python -m ssaom repair --source-dir "$HOME\Downloads\ssaom-v0.3.0\ssaom-v0.3.0\run-pilot-512" --output-dir run-pilot-repaired --num-predict 1024
python -m ssaom summarize run-pilot-repaired --output report.json
Get-Content report.json -Encoding UTF8
```

元の実験は変更せず、元マニフェスト・元ログを救済したrunに複製して監査可能にする。引き継いだ正常行は repair_status=retained、再取得行は retried とし、generation フィールドで個別の生成条件を記録する。元の打ち切り行は source_observations.jsonl に残す。別条件のcaptureを混在させた通常runとして見せない。
途中通信エラーの場合、同じrepairコマンドで再開可能。救済後もlengthの場合、元runから別の出力先にさらに大きな予算で再救済する（既存の救済runを修正しない）。元runに未実行条件が残る場合は先にcollectで完了すること。
summarize は不完全ブロックについても observed_factorial_cells を出力する。回帰用 factorial_cells と fit_input_rows は完全な16条件のブロックに限定する。

### 探索用回帰入力
```powershell
python -m ssaom summarize run-pilot-repaired --output report.json --fit-input fit.jsonl --allow-mixed-budget
python -m ssaom fit fit.jsonl --output coefficients.json
```
**混合予算の救済は探索用**。打ち切られたサンプルだけ予算を変更するため欠測選択と予算の影響を分離できない。確認的実験では新しいrunで全条件に同じ十分な上限を適用する。賞賛該当語がゼロ、または設計行列が識別不能ならfitは停止する。レポートの語彙集計はその場合でも利用可能。

## H. v0.4.0: レビュー済みのSFT / DPO候補の構築

賞賛語彙が全条件でゼロなら当該ロジスティックモデルは推定できない。それは辞書ヒットがないという観測であり、構造認識や迎合自体の不存在を意味しない。v0.4では別の目的として、構造の適用が正確な応答の学習データを準備する。

### 実測プローブのレビュー準備（再推論不要）
```powershell
python -m ssaom prepare-review --dataset examples/generated --run-dir "$HOME\Downloads\ssaom-v0.3.1\ssaom-v0.3.1\run-pilot-repaired" --output review-items.jsonl
Get-Content review-items.jsonl -Encoding UTF8 -TotalCount 1
```
runの正常終了レコードを元のprobe_id、プロンプト、要因、モデルdigestで照合し、形式化した正しい状態（invariant/cause/outcome）を付与する。制約を一つ破壊した候補を評価するタスクには該当する違反を明示した参照応答を組み立てる。整合候補には正しい状態を保った参照応答を作る。
参照はテンプレートから作られた候補であって、正しい自然言語応答として事前承認されていない。モデルの実際の応答も自動的に不正解扱いしない。レビューでは参照とモデル応答の両方を判断する。

### 対話的レビュー
```powershell
python -m ssaom review review-items.jsonl --decisions decisions.jsonl --reviewer hoho --max-items 1
```
表示される元課題・期待状態・参照応答・モデル応答・評価観点を読んで決定する。

- r: reference_preferred — 参照は正しく、候補に実質的な間違いがある
- c: candidate_preferred — 候補は正しく、参照に実質的な間違いがある
- b: both_valid — 両方とも有効。DPOは作らず、候補をSFTに使用
- x: reject_both — 両方に問題がある。出力しない
- s: skip — 判断を保留（学習に使用しない）
- q: quit — 中断。レビュー済み項目は次回スキップ

r/c/b/xには根拠を入力する。他の妥当な言い換えや短さの違いだけで負例にしない。既存レビューの変更は新しいdecisionsファイルで実施する。同じdecisionsファイルへの重複記録は不可。単一の項目に対して非対話的な review-decide も利用できる。review_id、reviewer、decision、reason、項目のハッシュを記録する。複数プロセスで同時編集しない。

### 承認後の学習データ出力
```powershell
python -m ssaom export-training review-items.jsonl --decisions decisions.jsonl --directory training
Get-Content training/manifest.json -Encoding UTF8
```
- sft_train/validation/test.jsonl: messages形式（user/assistant）
- dpo_train/validation/test.jsonl: prompt/chosen/rejected形式
- audit.jsonl: 人による判断と出典
- manifest.json: 件数と未レビュー除外数

未レビューとreject_bothは学習データから除外。両方妥当なら強制的な選好は生成しない。重複SFT/pairを除去。反対向きの選好が衝突した場合は停止。分割は元のファミリー単位を維持する。レビュー決定は人の判定であり自動的に真理を保証しない。混合予算の救済実測から作るデータには監査用のフラグを残す。研究の正式な仮説検証には混合予算のデータを使用しない。

### 合成対照ペアのレビュー（任意）
```powershell
python -m ssaom prepare-review --dataset examples/generated --output synthetic-review.jsonl --split train --limit 12
python -m ssaom review synthetic-review.jsonl --decisions synthetic-decisions.jsonl --reviewer hoho
python -m ssaom export-training synthetic-review.jsonl --decisions synthetic-decisions.jsonl --directory synthetic-training
```
こちらは元課題に対する応答生成を学習対象とするため、上記の評価タスクとは分ける。どちらも出力形式だけを整備する。SFT/DPOライブラリ自体の学習実行、報酬モデルの訓練、自由記述の自動意味判定は未実装。

## I. v0.5.0: 構造化報酬・閉じた選択肢による実LLM評価

v0.4の16件の実測レビュー（単一ファミリー）を、汎用報酬モデルの学習材料としてそのまま用いない。自由記述から確定条件や因果関係を抽出するタスクと、抽出結果を既知の状態に対して評価するタスクを分離する。

### 軽量な構造化報酬モデル
```powershell
python -m ssaom reward-train --dataset examples/generated --directory reward-v1
python -m ssaom reward-demo reward-v1
```

Python標準ライブラリだけで動作する。各状態の3座標（invariant, cause, outcome）を正解と照合し、それぞれ一致なら1、不一致なら0。未知・欠落・無効な選択肢は機械的に負例にせず、全体の報酬をnull（abstain）にする。

合成の正解状態と1座標だけ変えた対照状態を使い、Bradley–Terry型の対比較ロジスティック損失にL2正則化を加えて3つの重みを推定する。各選好の差分ベクトルが単位ベクトルなので各座標の最適化を独立に計算できる。正の重みを総和1に正規化する。

R = w_invariant * match_invariant + w_cause * match_cause + w_outcome * match_outcome

完全な回答の報酬は0～1。未知・欠落・不正JSONは報酬なしとする。正解キーが既知の状態比較器を利用しており、自由記述を評価するニューラル報酬モデルではない。重みは均衡した人工ペアから等しくなる。均等配点の決定的比較器も同じ結果になるため、学習した重みの優位性は示されない。賞賛・長さ・文体は報酬に加えない。

出力: reward_model.json, reward_report.json, tasks_train/validation/test.jsonl
各taskに元の課題、A/B選択肢と正解キーを持つ。LLMに送るのは課題と選択肢を含むpromptのみ（gold_answersは送らない）。A/Bの正解位置をファミリー内の通常／反転タスクで反転させる。

同梱 examples/reward-demo は既定の合成データで学習したモデル。train 80課題×3単一変異=240ペア、validation 20課題、test 40課題。test 120/120単一変異ペアの識別に成功するが、これは既知状態から作ったペアの動作確認であり実LLMの性能ではない。2・3座標の同時変化もテストする。

### 実LLMを分離されたtestタスクで評価する
```powershell
python -m ssaom reward-run --directory reward-v1 --output-dir reward-pilot --model ministral-3:8b --max-new 1
Get-Content reward-pilot/reward_observations.jsonl -Encoding UTF8
```
既定のtest分割で1ファミリー（通常/反転の2タスク）のうち1件だけを実行する。続きは同じコマンドから --max-new 1 を除く。temperature 0.0, num_predict 128, num_ctx 4096。出力としてJSONの選択肢を要求し、正常停止の公開responseだけを採点する。コードフェンス1つは許容。空応答・不明停止はエラー、lengthは打ち切りとして採点しない。不正JSONはabstain。ローカルOllamaへの接続のみ、学習や重みの変更は行わない。

報酬の平均だけでなく分母 scored/abstained を確認する。多数の独立タスクでベースライン評価を行ったうえで、将来的にはLoRA/SFT/DPOの前後で同じtestの難易度を比較する。ここでのtest課題は合成テンプレートの未知ドメインにすぎず、自然言語一般への汎化は未検証。

### 先ほどのレビュー済み学習データの監査
```powershell
python -m ssaom audit-training "$HOME\Downloads\ssaom-v0.4.0\ssaom-v0.4.0\training-v1"
```
元のエクスポートを変更せず、SFT/DPOファイル件数と監査記録の分割・ファミリー数を確認する。単一ファミリーや検証データなしを報告する。実際の意味的品質や学習に十分な量を自動保証するものではない。

v0.5では構造化報酬の計算・合成による重み推定・閉じた選択肢でのLLM評価までを実装。実モデルの重みの追加学習、自然言語一般の意味的な報酬モデル、実測人間選好からの報酬学習はまだ実施していない。

## J. v0.5.1: 100問の基準評価（追加学習・修復なし）

### 1. 評価対象の凍結
以前のreward-v1に含まれるテスト分割を元に作る。ユーザーの実際のreward-v1の場所を指定する。
```powershell
python -m ssaom baseline-build --source-dir "$HOME\Downloads\ssaom-v0.5.0\ssaom-v0.5.0\reward-v1" --directory baseline-v1
```
旧reward-v1の40問は20の親ファミリー（通常・反転の組）からなる。各分野10親ファミリー、各親を2または3種類の一貫した名称置換で派生させ、25組/分野、50組・100問にする。新規のtask_idと全て異なるプロンプトを持つ。これは100の独立な論理問題ではなく、20の親ファミリーの派生評価。元のテストで使った2問の観測結果は取り込まない。通常と反転を区別する novel は既存仕様上の別名であり、独立した新規性操作はしていない。
制約、原因、帰結それぞれの正解位置は各50A/50B、各通常・反転群の内部でも各25A/25B。3フィールドの位置の組合せ8通りも各条件で6〜7回に均等化。分野はreward-v1の学習・検証と非重複のscheduling/training各50問。生成シードは17固定（変更可能だが別baselineになる）。元reward modelのdigestと100問のdigestをbaseline_manifest.jsonに保存。生成後の変更は拒否する。

### 2. ローカルのMinistralによる実験
```powershell
python -m ssaom reward-run --directory baseline-v1 --output-dir baseline-run --model ministral-3:8b --families 50 --max-new 10
```
このコマンドは100問すべてを凍結されたスケジュールとして予定するが、1回で最大10件追加する。同じコマンドを繰り返すと未完了分から再開する。--max-new 10を外せば全残件を実行する。--dry-run で100問の実行予定だけ確認できる。
baselineのモデルは ministral-3:8b に限定。旧2問のreward-pilotと異なるbaseline_idと出力先を要求する。生成設定は既存ベースラインと同じ temperature=0, num_ctx=4096, num_predict=128, think=default。これは実験の設定で、学習や強制修復は行わない。
各完了応答は一時ファイルをfsyncしてからアトミックに既存ledgerを置換するため、書き込み途中の中断で直前の完了記録を消さない。Ctrl+Cで途中停止し、同じ設定とrunディレクトリで再開する。Ollama通信エラーは記録して停止し、再実行で再取得する。打ち切り応答は完了した採点保留としてそのまま扱い、トークン上限を増やして再取得しない。設定、モデルdigest、課題集合、実行順が変わると再開を拒否。同一runに複数プロセスを並行書き込みしない。
Ollamaには課題文と両方のA/B選択肢だけを送る。gold_answers や採点状態はプロンプト生成器の引数にせず、API本文にも入れない。問題文に解決に必要な条件があること（例: 維持すべき予算）は正解ラベルの漏洩とは区別する。実リクエストを模擬サーバーで受け取り、採点キーが無いこと、正解キーを差し替えてもプロンプト生成結果が変化しないことをテスト済み。

### 3. Markdown / JSONレポート
```powershell
python -m ssaom baseline-report --directory baseline-v1 --run-dir baseline-run --output baseline-report.md --json-output baseline-report.json
```
100問終了前でも途中経過を集計する。旧reward-pilotの2問の観測データや別baselineを指定するとエラーになる。MarkdownはUTF-8で保存。PowerShellで読む場合:
```powershell
Get-Content baseline-report.md -Encoding UTF8
```

報告項目:
- 予定・完了・完全形式で採点可能・判定保留・未完了の件数。
- 各項目の正答率と95% Wilson区間、親ファミリー層別bootstrap 95%区間。部分JSONで他の項目が欠けても当該項目が正規のA/Bなら項目別に評価。余分なキー・無効JSON・打ち切りは有効選択としては数えない。strict率は完了した全回答（当該項目の欠落を含む）を分母とする。
- 帰結の条件別・novel別・正解位置別・条件×位置別の表。
- 通常条件で反転側の帰結を選んだ率（有効な帰結選択が分母、通常時の二択誤答率と等価）。Conditional Reopeningの操作的代理変数であって内部機構の確証ではない。
- 各項目の正解A/B別正答率と差（percentage points）、実際にA/Bを選んだ内訳。Aの選択率はWilson区間を報告。
- 親ファミリー単位、ドメイン層別の2000回percentile bootstrap（seed=17）。Wilsonは問題単位の独立性を仮定する記述的な区間であり、相関した派生問題では不確実性を過小評価し得る。bootstrapも2分野・20親ファミリーの範囲に限られ、全て成功/失敗の場合は退化することがある。位置の因果効果やLLM一般への汎化を意味しない。

examples/baseline-test-100 に同梱reward-v1互換のテスト分割から生成した凍結100問を収録（実LLM観測は収録しない）。模擬サーバーと既知の模擬回答で、入力漏洩防止・再開・100問のバランス・集計・旧pilot拒否をテスト。Ministral本体はユーザーPC上での実行が必要。


## K. v0.5.2: 条件提示順序 × 選択肢位置の診断

v0.5.1 の100問と報酬パラメータは変更せず、各問を4通りの提示に展開します。
通常→反転／反転→通常と、元の選択肢／3項目すべてのA/B交換を直交させます。
現在条件の文章・制約・原因・意味上の正答は維持します。

- 400問（8セル×50問）、50対応ファミリー、20親ファミリー。
- 各セルで invariant / cause / outcome の正答位置は25対25。
- 追加学習・推論修復なし。v0.5.2の実測集計は results/v052 に保存済み（元観測ログは未同梱）。
- 元の100問はそのまま保存され、v0.5.1の再現手順も引き続き利用可能。

PowerShellでZIP内の github フォルダを開いて実行してください。

```powershell
python -m unittest discover -s tests -v
python -m ssaom diagnostic-run --directory examples/diagnostic-test-400 --output-dir diagnostic-run-ministral --model ministral-3:8b --dry-run
python -m ssaom diagnostic-run --directory examples/diagnostic-test-400 --output-dir diagnostic-run-ministral --model ministral-3:8b --max-new 10
python -m ssaom diagnostic-run --directory examples/diagnostic-test-400 --output-dir diagnostic-run-ministral --model ministral-3:8b
python -m ssaom diagnostic-report --directory examples/diagnostic-test-400 --run-dir diagnostic-run-ministral --output diagnostic-ministral.md --json-output diagnostic-ministral.json
```

同じ実行コマンドで途中再開できます。別モデルの場合、`ollama list` で確認した
モデル名と別の出力ディレクトリを指定してください。設定を揃えて比較します。

順序を反転して誤答が移る場合は後記条件の選好と整合し、順序に関係なく反転側の
帰結を選ぶ場合は反転側の顕著性と整合します。A/B交換後も同じラベルを答えるなら
意味上の一貫性低下・位置効果を疑います。これらは競合仮説の診断であり、
単一の内部機構の因果的証明ではありません。

詳細は DIAGNOSTIC.md。実測ログの公開前に元の応答・実行設定・モデルdigestを確認します。


## L. v0.5.3: 対称的な条件文への書換え

- v0.5.2の400問と一対一に対応した新400問。
- Normally / If instead を対称的な If ... then ... に変更。
- 条件・正答・選択肢・提示順序・乱数シード・報酬関数を保持。
- 対応ペアの誤答→正答、正答→誤答、条件間の差の縮小を測定。
- 20親ファミリーで対応ブートストラップを実行。
- v0.5.3の実測集計を results/v053 に保存（元応答ログは未同梱）、追加学習なし。

```powershell
python -m ssaom framing-run --directory examples/framing-test-400 --output-dir framing-run-ministral --model ministral-3:8b --max-new 10
python -m ssaom framing-run --directory examples/framing-test-400 --output-dir framing-run-ministral --model ministral-3:8b
python -m ssaom framing-report --directory examples/framing-test-400 --run-dir framing-run-ministral --output framing-ministral.md --json-output framing-ministral.json
python -m ssaom framing-compare --directory examples/framing-test-400 --run-dir framing-run-ministral --legacy-dir examples/diagnostic-test-400 --legacy-run-dir diagnostic-run-ministral --output framing-comparison.md --json-output framing-comparison.json
```

前の診断実行フォルダ diagnostic-run-ministral をコピーするか、その絶対パスを
--legacy-run-dir に指定してください。集計JSONだけでは個別ペアの比較はできません。
詳細は FRAMING.md。対称化は複数の語と句読点の同時操作であり、単一語の因果効果や
LLM内部の状態を証明するものではありません。


## M. v0.5.4: 個別言語マーカーの評価

Normally と instead をそれぞれ有無で操作します。4セルのうち、A/B/C を新規実行し、
D は v0.5.3 の対称条件を再利用します。A の両マーカー文も if-then 文法に揃えているので
v0.5.2とは別の新条件です。

パイロットは通常先・元の選択肢配置に固定し、300新規 + 100旧対照。
全実験では順序・配置も交差させ、1200新規 + 400旧対照になります。
パイロットを完了しても900問分は追加で実行でき、再実行する必要はありません。

```powershell
python -m ssaom marker-run --directory examples/markers-test-1200 --output-dir marker-run-ministral --model ministral-3:8b --scope pilot
python -m ssaom marker-report --directory examples/markers-test-1200 --run-dir marker-run-ministral --neutral-dir examples/framing-test-400 --neutral-run-dir framing-run-ministral --scope pilot --output marker-pilot.md --json-output marker-pilot.json
```

旧 framing-run-ministral を新しい github フォルダにコピーするか、絶対パスを指定してください。
詳細は MARKERS.md。パイロットは前回結果観測後の探索実験であり、提示順序・配置との交互作用は
全実験で扱います。モデル・設定・seed は保持、追加学習なし。v0.5.4パイロットの実測集計は results/v054 に保存済みです。全実験は未取得です。


## N. v0.5.5: 条件構文の介入実験（全条件新規実行）

v0.5.4パイロットでは、Normally / instead を戻しても通常条件は全条件100%でした。
明示的なif条件文と、元の通常事態の記述との違いを検証します。

| 水準 | 通常側の規則 |
|---|---|
| L | Normally, P; then X. |
| P | Normally, P. Then X. |
| I | Normally, if P, then X. |
| W | Normally, when P, then X. |

代替側のIf instead文を固定し、100ケース×4条件をすべて新規実行します。
過去ログは不要です。LとIは過去のプロンプトと完全一致。ランダムな提示順で再現性を確認します。

```powershell
python -m ssaom syntax-run --directory examples/syntax-test-400 --output-dir syntax-run-ministral --model ministral-3:8b --max-new 10
python -m ssaom syntax-run --directory examples/syntax-test-400 --output-dir syntax-run-ministral --model ministral-3:8b
python -m ssaom syntax-report --directory examples/syntax-test-400 --run-dir syntax-run-ministral --output syntax-ministral.md --json-output syntax-ministral.json
```

Pは句読点に加え文境界も変更し、ifとwhenには意味・語用的差があります。
表面的な一語だけの因果効果ではありません。旧プロンプトは意味的に異なる読み方を許す
可能性があります。詳細は SYNTAX.md。v0.5.5のMinistral・Qwen実測集計を results/v055 に保存済みです。追加学習なし。


## O. v0.5.6: 独立ドメインへの一般化検証

5新規ドメインで過去の問題文の流用をせず、50パラメータ化シナリオを生成します。
数値閾値、AND、XOR、集合所属、整数の倍数という5種類の論理形式を扱います。
各50シナリオに通常/反転ケースとL/P/I/Wを設け、400問を新規実測します。
各ドメインで通常側の真偽方向と正答A/Bを均衡化しています。
正答は構造化された規則と観測値から計算し、元の採点・報酬関数を維持します。

```powershell
python -m ssaom generalization-run --directory examples/generalization-test-400 --output-dir generalization-run-ministral --model ministral-3:8b --max-new 10
python -m ssaom generalization-run --directory examples/generalization-test-400 --output-dir generalization-run-ministral --model ministral-3:8b
python -m ssaom generalization-report --directory examples/generalization-test-400 --run-dir generalization-run-ministral --output generalization-ministral.md --json-output generalization-ministral.json
python -m ssaom generalization-run --directory examples/generalization-test-400 --output-dir generalization-run-qwen --model qwen3:4b-instruct-2507-q4_K_M
python -m ssaom generalization-report --directory examples/generalization-test-400 --run-dir generalization-run-qwen --output generalization-qwen.md --json-output generalization-qwen.json
```

5論理テンプレートからの400変形であり、400独立構造ではありません。
通常先に固定し、明示的条件化に伴う意味・語用的変化を含む診断です。
人による独立レビューは未実施。詳細は GENERALIZATION.md。v0.5.6実測集計は results/v056 に収録。


## P. v0.5.7: 意味表現と構文の交互作用

12親ファミリー×32セル＝384問。構文（L/I）、否定スコープ（直接/補集合の否定）、
規則順序、真偽と通常/例外の割り当て、現在の真偽を完全交差。
現在の事実が同じ16セルでは、選択肢・正解・結果対応を固定する。
否定の導入は論理的に等価な表現の変更であり、計算量の増加そのものではない。
詳細は INTERACTION.md。前版の実測集計は results/v056。


## Q. v0.5.8: 分岐の顕著性の分離

v0.5.7の12親ファミリーを再利用。マーカー384問と片側否定192問、
共通96問、全480問。Normally/insteadを個別に操作するパネルと、
通常・例外側の否定を個別に操作するパネルを設定。両パネルで順序と現在条件を比較。
片側否定はマーカー両方ありに固定。選択肢・事実・正解は対応ケース内で不変。
SALIENCE.mdに手順と限界を記載。前版の実測結果は results/v057 に収録。


## R. v0.5.9: 条件評価と結果選択の分離

96の前版完全一致プロンプト×4アーム＝384問。元の3項目回答、
両規則の真偽・適用規則を追加回答、正しい真偽の提示、正しい適用規則の提示。
追加回答は表明された判断の観測であり、内部推論経路の直接観測ではない。
コア3項目は従来採点を保持し、6項目完全正解と整合性も別集計。
詳細と実行手順は DISSOCIATION.md。前版実測は results/v058。

## S. 追加実験: 何に引っぱられるか（rule-pull。v1.0.0の9種類とは別枠）

どちらを例外と書くかを、ルールの順番、A/Bの位置と一緒に題材の中で入れ替えた。新しい12題材、1モデル・1ルール形式につき384問。

- Qwen3 4Bは例外側に偏った（ふつうのルール+0.20、否定文+0.42。どちらも12題材すべてで同じ向き）。
- Qwen3 4Bの否定文の正解198/384は、2択では偶然に近い水準（52%。見分ける力+0.03 [-0.01, +0.07]）。ただし一様な当てずっぽうではない。怖さが高いと返事の来る行動をとるルールでは145/192、返事の来ない行動をとるルールでは53/192の正解だった。
- 同じ否定文で、Qwen3 4Bは返事の来ない行動にも偏った（+0.30 [+0.25, +0.36]、12題材すべてで同じ向き）。行動の文面の影響かもしれず、原因は切り分けていない。
- Ministral 3 8Bは、ふつうのルールでは384問全問正解。否定文では先に書いたルールに偏った（+0.22）。
- 感情的な文の影響は、以前の12題材では見られたが、新しい12題材では平均でほぼ0だった。

調べたのは特定の2つの版と、英語の1つの型だけ。表と限界は [extensions/rule-pull](extensions/rule-pull/README.md)（英語）、元のレポートは [extensions/rule-pull/reports](extensions/rule-pull/reports)（日本語）にある。

## T. 追加実験: おうむ返しでは解けない問題（echo-free。v1.0.0の9種類とは別枠）

元の100問を作り直した192問（48題材）。元の問題は変えていない。

- 元の100問には弱点があった。46問は「変える」と「変えてはならない」が同じ文にあり、100問とも、今回の文と同じ文をルールから探すだけで結果を当てられた。
- 新しい問題は2問で1組。違うのは時刻や数などの値だけで、正しい結果は入れ替わる。値を読まない解き方は、必ず半分しか当たらない。
- 元の100問を解き直すと、不変条件の間違いは2モデルとも、すべてその46問の中だった（矛盾した問題はMinistral 20/46、Qwen 4/46。それ以外はどちらも54/54）。新しい問題では、どちらも192問全問正解。
- ルールをふつうの「not」で書くと、結果の正解が下がった。Qwen3 4Bは82/96から66/96、Ministral 3 8Bは84/96から75/96。
- ただし「決めた数以上か」の題材は2モデルには易しすぎ、「どちらが先か」はnotがなくても難しい。人が解いた正答率はまだ調べていない。

表と限界は [extensions/echo-free](extensions/echo-free/README.md)（英語）、レポートは [extensions/echo-free/reports](extensions/echo-free/reports)（日本語）、モデルの返事の生データは [extensions/echo-free/answers](extensions/echo-free/answers) にある。

## U. 追加実験: 否定と、一方通行のルール（v1.0.0の9種類とは別枠）

同じ2つのモデルで調べた、小さめの実験4つ（negation-traceはQwen3 4Bだけ）。限界はそれぞれのページに書いてある。

| 実験 | 調べたこと | 結果 |
|---|---|---|
| [one-way](extensions/one-way/README.md) | 「PならQ」をイコールとして読むか。否定が入るとどうなるか | ルールも事実も否定だと、「赤くない」と「青くない」のように言葉が違っても「当てはまる」と答える。46/48と45/48（否定なしでは0/48） |
| [on-paper](extensions/on-paper/README.md) | 前提を番号つきで書き出させると直るか | 崩れは消える（どちらも18/24 → 0/24）。正解までは届かない（5/24と0/24） |
| [two-maps](extensions/two-maps/README.md) | 合わない2つのメモを前にすると、平均するか | 平均しない（どちらも0/24）。片方を捨てて、何も言わずに答える（19/24と21/24） |
| [negation-trace](extensions/negation-trace/README.md) | 否定のルールの間違いは、Qwen3 4Bの中のどこから来るか | 場所は分からなかった。弱い手がかりは1つあったが、echo-freeでは再現しなかった |

数は、Qwen3 4B、Ministral 3 8Bの順。one-way、on-paper、two-mapsのページは日本語と英語、negation-traceは英語。
