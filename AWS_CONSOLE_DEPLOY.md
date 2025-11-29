# AWSコンソールでのデプロイ手順

このドキュメントでは、AWSマネジメントコンソール（GUIベース）を使用してWeather MCP ServerをECS Fargateにデプロイする手順を説明します。

## 目次

1. [前提条件](#前提条件)
2. [ECRリポジトリの作成とイメージのプッシュ](#step-1-ecrリポジトリの作成とイメージのプッシュ)
3. [IAMロールの作成](#step-2-iamロールの作成)
4. [CloudWatch Logsの設定](#step-3-cloudwatch-logsの設定)
5. [セキュリティグループの作成](#step-4-セキュリティグループの作成)
6. [ECSクラスターの作成](#step-5-ecsクラスターの作成)
7. [タスク定義の作成](#step-6-タスク定義の作成)
8. [ECSサービスの作成](#step-7-ecsサービスの作成)
9. [動作確認](#step-8-動作確認)

---

## 前提条件

- AWSアカウントを持っていること
- Docker Desktopがインストールされ、起動していること
- AWS CLIがインストールされていること（ECRへのログインに必要）

---

## Step 1: ECRリポジトリの作成とイメージのプッシュ

### 1-1. ECRリポジトリの作成

1. AWSマネジメントコンソールにログイン
2. リージョンを **us-east-1** に変更
3. 検索バーで「**ECR**」と入力し、「Elastic Container Registry」を選択
4. 左メニューから「**リポジトリ**」を選択
5. 「**リポジトリを作成**」ボタンをクリック
6. 以下の設定を入力：
   - **可視性の設定**: プライベート
   - **リポジトリ名**: `weather-mcp-server`
   - **イメージスキャン**: 「プッシュ時にスキャン」を有効化
   - **暗号化設定**: AES-256
7. 「**リポジトリを作成**」ボタンをクリック

### 1-2. Dockerイメージのビルドとプッシュ

コマンドラインで以下を実行：

```bash
# Windowsの場合 (PowerShell)
cd d:\agentcore_study\mcp-server

# AWSアカウントIDを取得
$AWS_ACCOUNT_ID = aws sts get-caller-identity --query Account --output text
$AWS_REGION = "us-east-1"

# ECRにログイン
aws ecr get-login-password --region $AWS_REGION | docker login --username AWS --password-stdin "$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com"

# Dockerイメージをビルド
docker build -t weather-mcp-server:latest .

# タグ付け
docker tag weather-mcp-server:latest "$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/weather-mcp-server:v1.0.0"

# ECRにプッシュ
docker push "$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/weather-mcp-server:v1.0.0"
```

```bash
# Mac/Linuxの場合 (Bash)
cd /path/to/mcp-server

# AWSアカウントIDを取得
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
AWS_REGION="us-east-1"

# ECRにログイン
aws ecr get-login-password --region ${AWS_REGION} | docker login --username AWS --password-stdin ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com

# Dockerイメージをビルド
docker build -t weather-mcp-server:latest .

# タグ付け
docker tag weather-mcp-server:latest ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/weather-mcp-server:v1.0.0

# ECRにプッシュ
docker push ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/weather-mcp-server:v1.0.0
```

---

## Step 2: IAMロールの作成

### 2-1. ECSタスク実行ロールの作成

1. AWSマネジメントコンソールで「**IAM**」を検索
2. 左メニューから「**ロール**」を選択
3. 「**ロールを作成**」ボタンをクリック
4. **信頼されたエンティティタイプ**を選択：
   - 「AWSのサービス」を選択
   - **ユースケース**: 「Elastic Container Service」を選択
   - 「Elastic Container Service Task」を選択
   - 「次へ」をクリック
5. **許可ポリシーをアタッチ**：
   - 検索バーで「**AmazonECSTaskExecutionRolePolicy**」を検索
   - チェックボックスをオンにする
   - 「次へ」をクリック
6. **ロール名**を入力：
   - ロール名: `ecsTaskExecutionRole`
   - 説明: 任意（例: ECS Fargate tasks execution role）
7. 「**ロールを作成**」ボタンをクリック

### 2-2. ロールARNをメモ

1. 作成したロール `ecsTaskExecutionRole` をクリック
2. 「**ARN**」をコピーしてメモ（後で使用）
   - 例: `arn:aws:iam::123456789012:role/ecsTaskExecutionRole`

---

## Step 3: CloudWatch Logsの設定

1. AWSマネジメントコンソールで「**CloudWatch**」を検索
2. 左メニューから「**ロググループ**」を選択
3. 「**ロググループの作成**」ボタンをクリック
4. 以下を入力：
   - **ロググループ名**: `/ecs/weather-mcp-server`
   - **保持期間**: 任意（例: 7日間）
5. 「**作成**」ボタンをクリック

---

## Step 4: セキュリティグループの作成

### 4-1. デフォルトVPCを確認

1. AWSマネジメントコンソールで「**VPC**」を検索
2. 左メニューから「**VPC**」を選択
3. デフォルトVPCの **VPC ID** をメモ（例: vpc-12345678）

### 4-2. セキュリティグループの作成

1. 左メニューから「**セキュリティグループ**」を選択
2. 「**セキュリティグループを作成**」ボタンをクリック
3. 以下を入力：
   - **セキュリティグループ名**: `weather-mcp-sg`
   - **説明**: Security group for Weather MCP Server
   - **VPC**: デフォルトVPCを選択
4. **インバウンドルール**セクション：
   - 「**ルールを追加**」をクリック
   - **タイプ**: カスタムTCP
   - **ポート範囲**: 8000
   - **ソース**: 0.0.0.0/0（全てのIPから）
   - **説明**: Allow HTTP traffic to MCP server
5. 「**セキュリティグループを作成**」ボタンをクリック
6. 作成したセキュリティグループの **セキュリティグループID** をメモ（例: sg-0abcd1234efgh5678）

---

## Step 5: ECSクラスターの作成

1. AWSマネジメントコンソールで「**ECS**」を検索
2. 左メニューから「**クラスター**」を選択
3. 「**クラスターの作成**」ボタンをクリック
4. **クラスター名**を入力：
   - クラスター名: `mcp-servers-cluster`
   - 説明: Cluster for multiple MCP servers（任意）
5. **インフラストラクチャ**:
   - 「AWS Fargate (サーバーレス)」を選択（デフォルト）
6. **モニタリング**（オプション）:
   - Container Insightsを有効化（推奨）
7. 「**作成**」ボタンをクリック

---

## Step 6: タスク定義の作成

### 6-1. 新しいタスク定義を作成

1. 左メニューから「**タスク定義**」を選択
2. 「**新しいタスク定義の作成**」ボタンをクリック
3. 「**新しいタスク定義の作成**」を選択（JSONエディタは使用しない）

### 6-2. タスク定義ファミリーの設定

**タスク定義の設定**:
- **タスク定義ファミリー名**: `weather-mcp-server`

**インフラストラクチャの要件**:
- **起動タイプ**: AWS Fargate
- **オペレーティングシステム/アーキテクチャ**: Linux/X86_64
- **タスクサイズ**:
  - CPU: 0.25 vCPU
  - メモリ: 0.5 GB

**タスクロール**:
- タスクロール: なし（このアプリでは不要）
- **タスク実行ロール**: `ecsTaskExecutionRole`（Step 2で作成）

### 6-3. コンテナの設定

**コンテナ - 1** セクション:

**基本設定**:
- **コンテナ名**: `weather-mcp-server`
- **イメージURI**: `<AWSアカウントID>.dkr.ecr.us-east-1.amazonaws.com/weather-mcp-server:v1.0.0`
  - 例: `123456789012.dkr.ecr.us-east-1.amazonaws.com/weather-mcp-server:v1.0.0`
- **必須コンテナ**: はい（チェック）

**ポートマッピング**:
- 「**ポートマッピングを追加**」をクリック
  - **コンテナポート**: 8000
  - **プロトコル**: TCP
  - **ポート名**: weather-mcp-8000-tcp（自動入力）
  - **アプリケーションプロトコル**: HTTP

**環境変数**（オプション）:
- 必要に応じて環境変数を追加

**ログ収集**:
- **ログドライバー**: awslogs
- **ログ設定**:
  - **awslogs-group**: `/ecs/weather-mcp-server`
  - **awslogs-region**: `us-east-1`
  - **awslogs-stream-prefix**: `ecs`

### 6-4. タスク定義を作成

1. 全ての設定を確認
2. 「**作成**」ボタンをクリック

---

## Step 7: ECSサービスの作成

### 7-1. サービスの作成

1. クラスター画面で `mcp-servers-cluster` をクリック
2. 「**サービス**」タブを選択
3. 「**作成**」ボタンをクリック

### 7-2. 環境の設定

**環境**:
- **既存のクラスター**: `mcp-servers-cluster`
- **コンピューティングオプション**: 起動タイプ
- **起動タイプ**: FARGATE

### 7-3. デプロイ設定

**デプロイ設定**:
- **アプリケーションタイプ**: サービス
- **タスク定義**:
  - **ファミリー**: `weather-mcp-server`
  - **リビジョン**: LATEST（または特定のリビジョン）
- **サービス名**: `weather-mcp-service`
- **サービスタイプ**: レプリカ
- **必要なタスク**: 1

### 7-4. ネットワーキング

**ネットワーキング**:
- **VPC**: デフォルトVPCを選択
- **サブネット**: 2つ以上のパブリックサブネットを選択
- **セキュリティグループ**:
  - 「既存のセキュリティグループを使用」を選択
  - `weather-mcp-sg`（Step 4で作成）を選択
- **パブリックIP**: オン（有効化）

### 7-5. ロードバランシング

**ロードバランシング**（オプション）:
- 今回は「ロードバランシングなし」を選択
- 本番環境では Application Load Balancer の使用を推奨

### 7-6. サービスの自動スケーリング

**サービスの自動スケーリング**（オプション）:
- 今回は「サービスの自動スケーリングを使用しない」を選択

### 7-7. サービスを作成

1. 全ての設定を確認
2. 「**作成**」ボタンをクリック
3. サービスが作成されるまで待機（数分かかる場合があります）

---

## Step 8: 動作確認

### 8-1. タスクのパブリックIPを取得

1. クラスター画面で `mcp-servers-cluster` をクリック
2. 「**タスク**」タブを選択
3. 実行中のタスクをクリック
4. 「**ネットワーキング**」セクションで **パブリックIP** をコピー
   - 例: 54.123.45.67

### 8-2. 動作確認

ブラウザまたはコマンドラインで確認：

```bash
# ブラウザで開く
http://<パブリックIP>:8000

# curlで確認
curl http://<パブリックIP>:8000
```

### 8-3. ログの確認

1. タスク画面で「**ログ**」タブを選択
2. またはCloudWatchで `/ecs/weather-mcp-server` ロググループを確認

---

## トラブルシューティング

### タスクが起動しない場合

1. **CloudWatch Logsを確認**:
   - `/ecs/weather-mcp-server` ロググループでエラーログを確認

2. **タスク定義を確認**:
   - イメージURIが正しいか
   - タスク実行ロールが正しく設定されているか

3. **セキュリティグループを確認**:
   - ポート8000が開放されているか

4. **サブネットを確認**:
   - パブリックサブネットを選択しているか
   - パブリックIPが有効化されているか

### 接続できない場合

1. **セキュリティグループのインバウンドルールを確認**:
   - ポート8000が0.0.0.0/0から許可されているか

2. **タスクのステータスを確認**:
   - タスクが「RUNNING」状態か

3. **正しいポートでアクセスしているか**:
   - `http://<IP>:8000` （HTTPSではない）

---

## サービスの更新

新しいバージョンをデプロイする場合：

1. ECRに新しいイメージをプッシュ（v1.0.1など）
2. タスク定義の新しいリビジョンを作成
   - イメージタグを新しいバージョンに変更
3. サービスを更新:
   - サービス画面で「更新」ボタンをクリック
   - 新しいタスク定義リビジョンを選択
   - 「強制的に新しいデプロイ」にチェック
   - 「更新」ボタンをクリック

---

## リソースの削除

使用を終了する場合、以下の順序で削除：

1. **ECSサービスの削除**:
   - サービス画面で「削除」

2. **ECSタスクの停止**:
   - 自動的に停止されます

3. **ECSクラスターの削除**:
   - クラスターが空の場合のみ削除可能

4. **ECRリポジトリの削除**:
   - イメージを削除してからリポジトリを削除

5. **CloudWatch Logsグループの削除**

6. **セキュリティグループの削除**

7. **IAMロールの削除**:
   - 他のサービスで使用していないことを確認

---

## まとめ

AWSコンソールでのデプロイが完了しました！

**デプロイしたリソース**:
- ECRリポジトリ: `weather-mcp-server`
- ECSクラスター: `mcp-servers-cluster`
- ECSサービス: `weather-mcp-service`
- タスク定義: `weather-mcp-server`

**次のステップ**:
- Application Load Balancerの追加（本番環境推奨）
- 自動スケーリングの設定
- CloudWatch Alarmsの設定
- CI/CDパイプラインの構築

コマンドラインでのデプロイを希望する場合は、[deploy.sh](./deploy.sh)（Mac/Linux）または[deploy.ps1](./deploy.ps1)（Windows）を使用してください。
