#!/bin/bash
set -e  # エラーが発生したら即座に終了

# スクリプトのディレクトリに移動
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}"

# =============================================================================
# Weather MCP Server - ECS Fargate デプロイスクリプト
# パターン3: 1つのクラスターに複数サービス（本番版）
# タグ戦略: latest + セマンティックバージョン + Gitコミットハッシュ
# =============================================================================

# 設定
AWS_REGION="us-east-1"
REPOSITORY_NAME="weather-mcp-server"
CLUSTER_NAME="mcp-servers-cluster"  # 複数のMCPサーバーを管理するクラスター
SERVICE_NAME="weather-mcp-service"
TASK_FAMILY="weather-mcp-server"
CONTAINER_NAME="weather-mcp-server"
LOG_GROUP="/ecs/weather-mcp-server"

# バージョン設定（必要に応じて変更）
VERSION="${VERSION:-v1.0.0}"  # 環境変数がなければデフォルト値を使用

echo "========================================="
echo "Weather MCP Server デプロイ開始"
echo "========================================="
echo "リージョン:        ${AWS_REGION}"
echo "バージョン:        ${VERSION}"
echo "クラスター:        ${CLUSTER_NAME}"
echo "サービス:          ${SERVICE_NAME}"
echo "========================================="

# =============================================================================
# Step 1: AWSアカウントIDとGitコミットハッシュを取得
# =============================================================================
echo ""
echo "Step 1: 環境情報を取得中..."
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
echo "  アカウントID: ${AWS_ACCOUNT_ID}"

# Gitコミットハッシュを取得（Gitリポジトリでない場合は "nogit" を使用）
if git rev-parse --git-dir > /dev/null 2>&1; then
    GIT_SHA=$(git rev-parse --short HEAD)
    echo "  Gitコミット:  ${GIT_SHA}"
else
    GIT_SHA="nogit"
    echo "  Gitコミット:  なし（Gitリポジトリではありません）"
fi

# ECRリポジトリのURIを構築
ECR_REPOSITORY_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${REPOSITORY_NAME}"
echo "  ECRリポジトリ: ${ECR_REPOSITORY_URI}"

# =============================================================================
# Step 2: ECRリポジトリの作成（存在しない場合）
# =============================================================================
echo ""
echo "Step 2: ECRリポジトリの確認・作成..."
if aws ecr describe-repositories --repository-names ${REPOSITORY_NAME} --region ${AWS_REGION} 2>/dev/null > /dev/null; then
    echo "  ✓ ECRリポジトリは既に存在します"
else
    echo "  ECRリポジトリを作成中..."
    aws ecr create-repository \
        --repository-name ${REPOSITORY_NAME} \
        --region ${AWS_REGION} \
        --image-scanning-configuration scanOnPush=true \
        --encryption-configuration encryptionType=AES256 > /dev/null
    echo "  ✓ ECRリポジトリを作成しました"
fi

# =============================================================================
# Step 3: ECRにログイン
# =============================================================================
echo ""
echo "Step 3: ECRにログイン中..."
aws ecr get-login-password --region ${AWS_REGION} | \
    docker login --username AWS --password-stdin ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com > /dev/null 2>&1
echo "  ✓ ECRログイン成功"

# =============================================================================
# Step 4: Dockerイメージのビルド
# =============================================================================
echo ""
echo "Step 4: Dockerイメージをビルド中..."
docker build -t ${REPOSITORY_NAME}:latest . > /dev/null
echo "  ✓ Dockerイメージのビルド完了"

# =============================================================================
# Step 5: Dockerイメージに複数タグを付ける（ベストプラクティス）
# =============================================================================
echo ""
echo "Step 5: Dockerイメージにタグ付け中..."

# タグ1: latest（開発・テスト用）
docker tag ${REPOSITORY_NAME}:latest ${ECR_REPOSITORY_URI}:latest
echo "  ✓ タグ付け: latest"

# タグ2: セマンティックバージョン（本番用）
docker tag ${REPOSITORY_NAME}:latest ${ECR_REPOSITORY_URI}:${VERSION}
echo "  ✓ タグ付け: ${VERSION}"

# タグ3: Gitコミットハッシュ（トレーサビリティ用）
docker tag ${REPOSITORY_NAME}:latest ${ECR_REPOSITORY_URI}:${GIT_SHA}
echo "  ✓ タグ付け: ${GIT_SHA}"

# タグ4: バージョン + コミットハッシュ（完全なトレーサビリティ）
docker tag ${REPOSITORY_NAME}:latest ${ECR_REPOSITORY_URI}:${VERSION}-${GIT_SHA}
echo "  ✓ タグ付け: ${VERSION}-${GIT_SHA}"

# =============================================================================
# Step 6: ECRにDockerイメージをプッシュ（全タグ）
# =============================================================================
echo ""
echo "Step 6: ECRにDockerイメージをプッシュ中..."
echo "  プッシュ中: latest"
docker push ${ECR_REPOSITORY_URI}:latest > /dev/null

echo "  プッシュ中: ${VERSION}"
docker push ${ECR_REPOSITORY_URI}:${VERSION} > /dev/null

echo "  プッシュ中: ${GIT_SHA}"
docker push ${ECR_REPOSITORY_URI}:${GIT_SHA} > /dev/null

echo "  プッシュ中: ${VERSION}-${GIT_SHA}"
docker push ${ECR_REPOSITORY_URI}:${VERSION}-${GIT_SHA} > /dev/null

echo "  ✓ 全タグのプッシュ完了"

# =============================================================================
# Step 7: CloudWatch Logsグループの作成
# =============================================================================
echo ""
echo "Step 7: CloudWatch Logsグループの確認・作成..."
if aws logs describe-log-groups --log-group-name-prefix ${LOG_GROUP} --region ${AWS_REGION} 2>/dev/null | grep -q ${LOG_GROUP}; then
    echo "  ✓ CloudWatch Logsグループは既に存在します"
else
    echo "  CloudWatch Logsグループを作成中..."
    aws logs create-log-group \
        --log-group-name ${LOG_GROUP} \
        --region ${AWS_REGION}
    echo "  ✓ CloudWatch Logsグループを作成しました"
fi

# =============================================================================
# Step 8: ECSタスク実行ロールの作成
# =============================================================================
echo ""
echo "Step 8: ECSタスク実行ロールの確認・作成..."
EXECUTION_ROLE_NAME="ecsTaskExecutionRole"
EXECUTION_ROLE_ARN="arn:aws:iam::${AWS_ACCOUNT_ID}:role/${EXECUTION_ROLE_NAME}"

if aws iam get-role --role-name ${EXECUTION_ROLE_NAME} 2>/dev/null > /dev/null; then
    echo "  ✓ ECSタスク実行ロールは既に存在します"
else
    echo "  ECSタスク実行ロールを作成中..."
    aws iam create-role \
        --role-name ${EXECUTION_ROLE_NAME} \
        --assume-role-policy-document file://ecs-task-execution-role-trust-policy.json > /dev/null

    # AWS管理ポリシーをアタッチ
    aws iam attach-role-policy \
        --role-name ${EXECUTION_ROLE_NAME} \
        --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy

    echo "  ✓ ECSタスク実行ロールを作成しました"
    echo "  ⏳ IAMロールの伝播を待機中（10秒）..."
    sleep 10
fi

# =============================================================================
# Step 9: タスク定義ファイルの生成
# =============================================================================
echo ""
echo "Step 9: タスク定義ファイルを生成中..."
export AWS_REGION
export EXECUTION_ROLE_ARN
# 本番環境では明示的なバージョンタグを使用（latest は使わない）
export ECR_IMAGE_URI="${ECR_REPOSITORY_URI}:${VERSION}"

# envsubstで環境変数を置換
envsubst < task-definition.template.json > task-definition.json
echo "  ✓ タスク定義ファイルを生成しました"
echo "  使用イメージ: ${ECR_IMAGE_URI}"

# =============================================================================
# Step 10: ECSクラスターの作成（複数サービス用の共通クラスター）
# =============================================================================
echo ""
echo "Step 10: ECSクラスターの確認・作成..."
if aws ecs describe-clusters --clusters ${CLUSTER_NAME} --region ${AWS_REGION} 2>/dev/null | grep -q "ACTIVE"; then
    echo "  ✓ ECSクラスター '${CLUSTER_NAME}' は既に存在します"
    echo "    （このクラスターは複数のMCPサービスで共有されます）"
else
    echo "  ECSクラスター '${CLUSTER_NAME}' を作成中..."
    aws ecs create-cluster \
        --cluster-name ${CLUSTER_NAME} \
        --region ${AWS_REGION} > /dev/null
    echo "  ✓ ECSクラスターを作成しました"
    echo "    （今後、他のMCPサーバーもこのクラスターにデプロイできます）"
fi

# =============================================================================
# Step 11: タスク定義の登録
# =============================================================================
echo ""
echo "Step 11: タスク定義をECSに登録中..."
TASK_DEFINITION_ARN=$(aws ecs register-task-definition \
    --cli-input-json file://task-definition.json \
    --region ${AWS_REGION} \
    --query 'taskDefinition.taskDefinitionArn' \
    --output text)
echo "  ✓ タスク定義を登録しました"
echo "    ARN: ${TASK_DEFINITION_ARN}"

# =============================================================================
# Step 12: VPCとサブネットの取得
# =============================================================================
echo ""
echo "Step 12: VPCとサブネットの情報を取得中..."

# デフォルトVPCを取得
VPC_ID=$(aws ec2 describe-vpcs \
    --filters "Name=isDefault,Values=true" \
    --query 'Vpcs[0].VpcId' \
    --output text \
    --region ${AWS_REGION})
echo "  VPC ID: ${VPC_ID}"

# パブリックサブネットを取得（最初の2つ）
SUBNET_IDS=$(aws ec2 describe-subnets \
    --filters "Name=vpc-id,Values=${VPC_ID}" \
    --query 'Subnets[0:2].SubnetId' \
    --output text \
    --region ${AWS_REGION} | tr '\t' ',')
echo "  サブネット: ${SUBNET_IDS}"

# =============================================================================
# Step 13: セキュリティグループの作成
# =============================================================================
echo ""
echo "Step 13: セキュリティグループの確認・作成..."
SG_NAME="weather-mcp-sg"

# 既存のセキュリティグループを検索
SECURITY_GROUP_ID=$(aws ec2 describe-security-groups \
    --filters "Name=group-name,Values=${SG_NAME}" "Name=vpc-id,Values=${VPC_ID}" \
    --query 'SecurityGroups[0].GroupId' \
    --output text \
    --region ${AWS_REGION} 2>/dev/null || echo "None")

if [ "${SECURITY_GROUP_ID}" != "None" ] && [ -n "${SECURITY_GROUP_ID}" ]; then
    echo "  ✓ セキュリティグループは既に存在します: ${SECURITY_GROUP_ID}"
else
    echo "  セキュリティグループを作成中..."
    SECURITY_GROUP_ID=$(aws ec2 create-security-group \
        --group-name ${SG_NAME} \
        --description "Security group for Weather MCP Server" \
        --vpc-id ${VPC_ID} \
        --region ${AWS_REGION} \
        --query 'GroupId' \
        --output text)

    # ポート8000を開放（全てのIPから）
    aws ec2 authorize-security-group-ingress \
        --group-id ${SECURITY_GROUP_ID} \
        --protocol tcp \
        --port 8000 \
        --cidr 0.0.0.0/0 \
        --region ${AWS_REGION} > /dev/null

    echo "  ✓ セキュリティグループを作成しました: ${SECURITY_GROUP_ID}"
fi

# =============================================================================
# Step 14: ECS Fargateサービスの作成または更新
# =============================================================================
echo ""
echo "Step 14: ECS Fargateサービスの確認・作成..."

# サービスが存在するか確認
SERVICE_EXISTS=$(aws ecs describe-services \
    --cluster ${CLUSTER_NAME} \
    --services ${SERVICE_NAME} \
    --region ${AWS_REGION} \
    --query 'services[0].status' \
    --output text 2>/dev/null || echo "NONE")

if [ "${SERVICE_EXISTS}" = "ACTIVE" ]; then
    echo "  既存のサービスを更新中..."
    aws ecs update-service \
        --cluster ${CLUSTER_NAME} \
        --service ${SERVICE_NAME} \
        --task-definition ${TASK_FAMILY} \
        --force-new-deployment \
        --region ${AWS_REGION} > /dev/null
    echo "  ✓ サービスを更新しました"
    echo "    新しいタスクがデプロイされます（ローリングアップデート）"
else
    echo "  新しいサービスを作成中..."
    aws ecs create-service \
        --cluster ${CLUSTER_NAME} \
        --service-name ${SERVICE_NAME} \
        --task-definition ${TASK_FAMILY} \
        --desired-count 1 \
        --launch-type FARGATE \
        --network-configuration "awsvpcConfiguration={subnets=[${SUBNET_IDS}],securityGroups=[${SECURITY_GROUP_ID}],assignPublicIp=ENABLED}" \
        --region ${AWS_REGION} > /dev/null
    echo "  ✓ サービスを作成しました"
fi

# =============================================================================
# Step 15: タスクの起動を待機
# =============================================================================
echo ""
echo "Step 15: タスクの起動を待機中..."
echo "  ⏳ タスクが起動するまで待機しています（最大5分）..."

aws ecs wait services-stable \
    --cluster ${CLUSTER_NAME} \
    --services ${SERVICE_NAME} \
    --region ${AWS_REGION}

echo "  ✓ タスクが正常に起動しました"

# =============================================================================
# Step 16: パブリックIPアドレスの取得
# =============================================================================
echo ""
echo "Step 16: パブリックIPアドレスを取得中..."

# タスクARNを取得
TASK_ARN=$(aws ecs list-tasks \
    --cluster ${CLUSTER_NAME} \
    --service-name ${SERVICE_NAME} \
    --region ${AWS_REGION} \
    --query 'taskArns[0]' \
    --output text)

if [ "${TASK_ARN}" != "None" ] && [ -n "${TASK_ARN}" ]; then
    # タスクの詳細情報を取得
    ENI_ID=$(aws ecs describe-tasks \
        --cluster ${CLUSTER_NAME} \
        --tasks ${TASK_ARN} \
        --region ${AWS_REGION} \
        --query 'tasks[0].attachments[0].details[?name==`networkInterfaceId`].value' \
        --output text)

    # パブリックIPを取得
    PUBLIC_IP=$(aws ec2 describe-network-interfaces \
        --network-interface-ids ${ENI_ID} \
        --query 'NetworkInterfaces[0].Association.PublicIp' \
        --output text \
        --region ${AWS_REGION})
else
    PUBLIC_IP="取得できませんでした"
fi

# =============================================================================
# デプロイ完了
# =============================================================================
echo ""
echo "========================================="
echo "✅ デプロイ完了！"
echo "========================================="
echo ""
echo "📋 デプロイ情報:"
echo "  リージョン:        ${AWS_REGION}"
echo "  クラスター:        ${CLUSTER_NAME}"
echo "  サービス:          ${SERVICE_NAME}"
echo "  タスク定義:        ${TASK_FAMILY}"
echo "  バージョン:        ${VERSION}"
echo "  Gitコミット:       ${GIT_SHA}"
echo ""
echo "🏷️  ECRイメージタグ:"
echo "  - ${ECR_REPOSITORY_URI}:latest"
echo "  - ${ECR_REPOSITORY_URI}:${VERSION}"
echo "  - ${ECR_REPOSITORY_URI}:${GIT_SHA}"
echo "  - ${ECR_REPOSITORY_URI}:${VERSION}-${GIT_SHA}"
echo ""
echo "🌐 アクセス情報:"
echo "  パブリックIP:      ${PUBLIC_IP}"
echo "  エンドポイント:    http://${PUBLIC_IP}:8000"
echo ""
echo "📊 確認コマンド:"
echo "  # サービス状態を確認"
echo "  aws ecs describe-services --cluster ${CLUSTER_NAME} --services ${SERVICE_NAME} --region ${AWS_REGION}"
echo ""
echo "  # ログを確認"
echo "  aws logs tail ${LOG_GROUP} --follow --region ${AWS_REGION}"
echo ""
echo "  # タスクを確認"
echo "  aws ecs list-tasks --cluster ${CLUSTER_NAME} --service-name ${SERVICE_NAME} --region ${AWS_REGION}"
echo ""
echo "  # クラスター内の全サービスを確認"
echo "  aws ecs list-services --cluster ${CLUSTER_NAME} --region ${AWS_REGION}"
echo ""
echo "🧪 動作確認:"
echo "  curl http://${PUBLIC_IP}:8000"
echo ""
echo "🔄 次回デプロイ時:"
echo "  # バージョンを指定してデプロイ"
echo "  VERSION=v1.0.1 ./deploy.sh"
echo ""
echo "📝 注意事項:"
echo "  - このクラスター(${CLUSTER_NAME})は複数のMCPサーバーで共有できます"
echo "  - 他のMCPサーバーをデプロイする際も同じクラスターを使用してください"
echo "  - 本番環境では明示的なバージョンタグ(${VERSION})を使用しています"
echo ""
echo "========================================="

# 一時ファイルの削除
rm -f task-definition.json
echo "✓ 一時ファイル(task-definition.json)を削除しました"
