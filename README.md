# 旅の余白

OpenAI APIで旅行条件に合わせた国内旅行プランを作る、小さなNode.jsアプリです。APIキーはサーバー環境だけで読み込み、ブラウザには送信しません。

## 起動方法

1. Python 3.10以降を用意します（Node.jsを使う場合は20.6以降）。
2. このフォルダで `.env.example` を `.env` にコピーします。
3. `.env` の `OPENAI_API_KEY` を自分のAPIキーに置き換えます。
4. `python3 server.py` を実行し、ブラウザで `http://localhost:8080` を開きます。

Node.jsを使う場合は `npm run start:local` で起動できます。`OPENAI_MODEL` と `PORT` は `.env` で変更できます。初期モデルは `gpt-6-luna` です。API利用にはOpenAI PlatformのAPIキーと利用可能なAPIクレジットが必要です。

## Renderへのデプロイ

1. Renderで「New +」→「Web Service」を選び、GitHubアカウントを接続して `owu131324118/travel-planner` へのアクセスを許可します。リポジトリは非公開のため、GitHub連携を使って選択してください。
2. RuntimeはNode、Build Commandは `npm install`、Start Commandは `npm start` にします。
3. Environment Variablesに `OPENAI_API_KEY` を登録します。`OPENAI_MODEL` は省略すると `gpt-6-luna` が使われます。

Renderでは `.env` を使わず、ダッシュボードのEnvironment Variablesに設定してください。

## できること

- 行き先、出発地、日数、予算、人数、同行者、時期、興味、旅のペースをもとにプランを作成
- 行き先を空欄にした場合は、条件に合う旅行先を提案
- 日ごとの観光、食事、休憩、移動を含むスケジュールと概算予算を表示
- スポットをGoogleマップで開く、プランをコピー、印刷・PDF保存

施設の料金や営業時間はAIによる目安です。訪問前に公式情報をご確認ください。
