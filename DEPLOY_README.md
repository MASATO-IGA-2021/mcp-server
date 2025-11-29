# Weather MCP Server - AWS ECS Fargateデプロイガイド

このドキュメントでは、Weather MCP ServerをAWS ECS Fargateにデプロイする方法を説明します。

## 📋 目次

- [概要](#概要)
- [アーキテクチャ](#アーキテクチャ)
- [デプロイ方法の選択](#デプロイ方法の選択)
- [前提条件](#前提条件)
- [クイックスタート（コマンドライン）](#クイックスタートコマンドライン)
- [AWSコンソールでのデプロイ](#awsコンソールでのデプロイ)
- [タグ戦略](#タグ戦略)
- [運用](#運用)
- [トラブルシューティング](#トラブルシューティング)

---

## 概要

Weather MCP ServerはAIエージェントから利用されるMCPサーバーです。このガイドでは、以下の構成でAWSにデプロイします：

- **リージョン**: us-east-1（AIエージェントと同じリージョン）
- **クラスター**: mcp-servers-cluster（複数MCPサーバーで共有）
- **起動タイプ**: AWS Fargate（サーバーレス）
- **タグ戦略**: セマンティックバージョン + Gitコミットハッシュ

---

## アーキテクチャ

```
┌─────────────────────────────────────────────────────┐
│ AIエージェントサービス (us-east-1)                   │
└─────────────────────────────────────────────────────┘
                        │
                        │ HTTP (低レイテンシー)
                        ↓
┌─────────────────────────────────────────────────────┐
│ AWS ECS Fargate (us-east-1)                         │
│                                                     │
│  ┌───────────────────────────────────────────────┐ │
│  │ クラスター: mcp-servers-cluster               │ │
│  │                                               │ │
│  │  ┌─────────────────────────────────────────┐ │ │
│  │  │ サービス: weather-mcp-service           │ │ │
│  │  │                                         │ │ │
│  │  │  ┌───────────────────────────────────┐ │ │ │
│  │  │  │ タスク (Fargate)                  │ │ │ │
│  │  │  │  - weather-mcp-server:v1.0.0      │ │ │ │
│  │  │  │  - パブリックIP: 自動割り当て      │ │ │ │
│  │  │  │  - ポート: 8000                   │ │ │ │
│  │  │  └───────────────────────────────────┘ │ │ │
│  │  └─────────────────────────────────────────┘ │ │
│  └───────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────┘
                        │
                        ↓
┌─────────────────────────────────────────────────────┐
│ サポートサービス                                     │
│  - ECR: Dockerイメージ保存                          │
│  - CloudWatch Logs: ログ収集                        │
│  - VPC: ネットワーク                                │
│  - Security Group: ファイアウォール                  │
└─────────────────────────────────────────────────────┘
```

---

## デプロイ方法の選択

### 方法1: コマンドライン（推奨）

**メリット**:
- ✅ 自動化が簡単
- ✅ 再現性が高い
- ✅ CI/CDに組み込みやすい
- ✅ バージョン管理が容易

**対象**:
- 開発者
- DevOpsエンジニア
- 繰り返しデプロイする場合

**スクリプト**:
- [deploy.sh](./deploy.sh) - Mac/Linux用
- [deploy.ps1](./deploy.ps1) - Windows用

### 方法2: AWSコンソール（GUI）

**メリット**:
- ✅ 視覚的にわかりやすい
- ✅ AWS初心者に優しい
- ✅ 細かい設定を確認しながら進められる

**対象**:
- AWS初心者
- 一度だけデプロイする場合
- 設定内容を学習したい場合

**ドキュメント**:
- [AWS_CONSOLE_DEPLOY.md](./AWS_CONSOLE_DEPLOY.md)

---

## 前提条件

### 必須

- [x] AWSアカウント
- [x] AWS CLI インストール済み
- [x] AWS認証情報設定済み (`aws configure`)
- [x] Docker Desktop インストール・起動済み

### 確認コマンド

```bash
# AWS CLIバージョン確認
aws --version

# AWS認証確認
aws sts get-caller-identity

# Dockerバージョン確認
docker --version

# Docker起動確認
docker ps
```

---

## クイックスタート（コマンドライン）

### Mac/Linuxの場合

```bash
# 1. プロジェクトディレクトリに移動
cd /path/to/mcp-server

# 2. デプロイスクリプトに実行権限を付与
chmod +x deploy.sh

# 3. デプロイ実行（デフォルトバージョン: v1.0.0）
./deploy.sh

# または、バージョンを指定
VERSION=v1.0.1 ./deploy.sh
```

### Windowsの場合

```powershell
# 1. プロジェクトディレクトリに移動
cd d:\agentcore_study\mcp-server

# 2. デプロイ実行（デフォルトバージョン: v1.0.0）
.\deploy.ps1

# または、バージョンを指定
$env:VERSION='v1.0.1'
.\deploy.ps1
```

### デプロイスクリプトの実行内容

スクリプトは以下のステップを自動実行します：

1. ✅ AWSアカウントID・Gitコミットハッシュ取得
2. ✅ ECRリポジトリ作成（初回のみ）
3. ✅ ECRログイン
4. ✅ Dockerイメージビルド
5. ✅ 複数タグ付け（latest, バージョン, コミットハッシュ）
6. ✅ ECRにプッシュ
7. ✅ CloudWatch Logsグループ作成
8. ✅ IAMロール作成（初回のみ）
9. ✅ タスク定義ファイル生成
10. ✅ ECSクラスター作成（初回のみ）
11. ✅ タスク定義登録
12. ✅ VPC・サブネット取得
13. ✅ セキュリティグループ作成（初回のみ）
14. ✅ ECSサービス作成/更新
15. ✅ タスク起動待機
16. ✅ パブリックIP取得・表示

---

## AWSコンソールでのデプロイ

詳細な手順は [AWS_CONSOLE_DEPLOY.md](./AWS_CONSOLE_DEPLOY.md) を参照してください。

**主要ステップ**:
1. ECRリポジトリ作成
2. Dockerイメージプッシュ（CLI使用）
3. IAMロール作成
4. CloudWatch Logsグループ作成
5. セキュリティグループ作成
6. ECSクラスター作成
7. タスク定義作成
8. ECSサービス作成

---

## タグ戦略

### 採用したタグ戦略（本番版）

1つのDockerイメージに対して、4つのタグを付けます：

```
weather-mcp-server:latest                 # 開発・テスト用
weather-mcp-server:v1.0.0                 # 本番用（セマンティックバージョン）
weather-mcp-server:abc1234                # トレーサビリティ用（Gitハッシュ）
weather-mcp-server:v1.0.0-abc1234         # 完全なトレーサビリティ
```

### タグの使い分け

| タグ | 用途 | 環境 |
|------|------|------|
| `latest` | 開発・ローカルテスト | 開発環境 |
| `v1.0.0` | 本番デプロイ（推奨） | 本番環境 |
| `abc1234` | デバッグ・調査 | 全環境 |
| `v1.0.0-abc1234` | 完全なトレース | 全環境 |

### バージョン管理のベストプラクティス

```bash
# 開発中
VERSION=v1.0.0-dev ./deploy.sh

# ステージング環境
VERSION=v1.0.0-rc1 ./deploy.sh

# 本番リリース
VERSION=v1.0.0 ./deploy.sh

# パッチリリース
VERSION=v1.0.1 ./deploy.sh

# マイナーバージョンアップ
VERSION=v1.1.0 ./deploy.sh
```

---

## 運用

### デプロイ後の確認

```bash
# サービスの状態確認
aws ecs describe-services \
  --cluster mcp-servers-cluster \
  --services weather-mcp-service \
  --region us-east-1

# タスクの一覧表示
aws ecs list-tasks \
  --cluster mcp-servers-cluster \
  --service-name weather-mcp-service \
  --region us-east-1

# ログのリアルタイム表示
aws logs tail /ecs/weather-mcp-server --follow --region us-east-1
```

### 動作確認

```bash
# パブリックIPを取得（デプロイスクリプトの出力から）
PUBLIC_IP=54.123.45.67

# ヘルスチェック
curl http://${PUBLIC_IP}:8000

# MCPエンドポイント確認
curl http://${PUBLIC_IP}:8000/mcp/v1
```

### サービスの更新（新バージョンデプロイ）

```bash
# 新バージョンをデプロイ
VERSION=v1.0.1 ./deploy.sh

# ローリングアップデートが自動実行される
# - 新しいタスクが起動
# - ヘルスチェック通過後、古いタスクが停止
```

### スケーリング

```bash
# タスク数を増やす（手動スケーリング）
aws ecs update-service \
  --cluster mcp-servers-cluster \
  --service weather-mcp-service \
  --desired-count 3 \
  --region us-east-1
```

### ログの確認

```bash
# 最新100行を表示
aws logs tail /ecs/weather-mcp-server --region us-east-1

# リアルタイムでログを追跡
aws logs tail /ecs/weather-mcp-server --follow --region us-east-1

# 特定の時間範囲のログを表示
aws logs tail /ecs/weather-mcp-server \
  --since 1h \
  --region us-east-1
```

---

## トラブルシューティング

### タスクが起動しない

**症状**: サービスは作成されたが、タスクが起動しない

**確認項目**:

1. **CloudWatch Logsを確認**:
   ```bash
   aws logs tail /ecs/weather-mcp-server --region us-east-1
   ```

2. **タスク定義のイメージURIを確認**:
   ```bash
   aws ecs describe-task-definition \
     --task-definition weather-mcp-server \
     --region us-east-1 \
     --query 'taskDefinition.containerDefinitions[0].image'
   ```

3. **IAMロールの権限を確認**:
   ```bash
   aws iam get-role --role-name ecsTaskExecutionRole
   ```

### 接続できない

**症状**: タスクは起動しているが、HTTPアクセスできない

**確認項目**:

1. **セキュリティグループを確認**:
   - ポート8000が0.0.0.0/0から許可されているか

2. **パブリックIPが割り当てられているか**:
   ```bash
   aws ecs describe-tasks \
     --cluster mcp-servers-cluster \
     --tasks <TASK_ARN> \
     --region us-east-1
   ```

3. **正しいポートでアクセスしているか**:
   - `http://<IP>:8000` （HTTPSではない）

### ECRプッシュエラー

**症状**: `docker push` が失敗する

**解決方法**:

1. **ECRに再ログイン**:
   ```bash
   aws ecr get-login-password --region us-east-1 | \
     docker login --username AWS --password-stdin \
     <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com
   ```

2. **リポジトリが存在するか確認**:
   ```bash
   aws ecr describe-repositories \
     --repository-names weather-mcp-server \
     --region us-east-1
   ```

---

## コスト見積もり

### 月額コスト（参考）

**ECS Fargate** (0.25 vCPU, 0.5 GB, us-east-1):
- タスク1個を24時間稼働: 約 $10.24/月
- タスク3個を24時間稼働: 約 $30.72/月

**その他のリソース**:
- ECR: 0.5GB以下は無料
- CloudWatch Logs: 5GB/月まで無料
- データ転送: 100GB/月まで無料

**合計（タスク1個）**: 約 $10-15/月

---

## クリーンアップ（削除）

### コマンドラインで削除

```bash
# 1. サービスを削除
aws ecs delete-service \
  --cluster mcp-servers-cluster \
  --service weather-mcp-service \
  --force \
  --region us-east-1

# 2. タスク定義の登録解除（全リビジョン）
aws ecs list-task-definitions \
  --family-prefix weather-mcp-server \
  --region us-east-1 \
  --query 'taskDefinitionArns[]' \
  --output text | \
  xargs -n1 aws ecs deregister-task-definition \
  --task-definition --region us-east-1

# 3. クラスターを削除
aws ecs delete-cluster \
  --cluster mcp-servers-cluster \
  --region us-east-1

# 4. ECRリポジトリを削除（イメージも削除される）
aws ecr delete-repository \
  --repository-name weather-mcp-server \
  --force \
  --region us-east-1

# 5. CloudWatch Logsグループを削除
aws logs delete-log-group \
  --log-group-name /ecs/weather-mcp-server \
  --region us-east-1

# 6. セキュリティグループを削除
aws ec2 delete-security-group \
  --group-name weather-mcp-sg \
  --region us-east-1
```

---

## ファイル一覧

```
mcp-server/
├── Dockerfile                                # Dockerイメージのビルド設定
├── src/
│   └── weather_mcp.py                       # MCPサーバーのソースコード
├── pyproject.toml                           # Python依存関係
├── uv.lock                                  # 依存関係ロックファイル
├── deploy.sh                                # Bashデプロイスクリプト
├── deploy.ps1                               # PowerShellデプロイスクリプト
├── task-definition.template.json           # タスク定義テンプレート
├── ecs-task-execution-role-trust-policy.json # IAMロール信頼ポリシー
├── DEPLOY_README.md                         # このファイル
├── AWS_CONSOLE_DEPLOY.md                    # コンソールデプロイ手順
└── .gitignore                               # Git除外設定
```

---

## 次のステップ

### 本番環境への移行

- [ ] Application Load Balancerの追加
- [ ] HTTPSの設定（ACM証明書）
- [ ] カスタムドメインの設定（Route 53）
- [ ] Auto Scalingの設定
- [ ] CloudWatch Alarmsの設定
- [ ] VPCピアリング（プライベート通信）

### CI/CDパイプライン

- [ ] GitHub Actionsの設定
- [ ] 自動テストの追加
- [ ] ブルーグリーンデプロイメント
- [ ] カナリアデプロイメント

### セキュリティ強化

- [ ] Secrets Managerで環境変数管理
- [ ] IAMロールの最小権限化
- [ ] VPCエンドポイント（ECR, CloudWatch）
- [ ] WAFの設定

---

## サポート

質問や問題がある場合:
- AWSドキュメント: https://docs.aws.amazon.com/ecs/
- MCPドキュメント: https://modelcontextprotocol.io/

---

**Happy Deploying! 🚀**
