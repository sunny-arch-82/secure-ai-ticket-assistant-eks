# Secure AI Ticket Assistant on Amazon EKS

A small portfolio-ready project that demonstrates Kubernetes deployment, load balancing, secure AWS access, basic autoscaling, Amazon Bedrock integration, and DynamoDB persistence.

## What this project demonstrates

- FastAPI backend for AI ticket handling
- Amazon Bedrock invocation from application code
- DynamoDB request history storage
- Dockerized app running as non-root
- EKS deployment with Deployment, Service, Ingress, and HPA
- AWS Load Balancer Controller for ALB-based ingress
- IRSA for pod-to-AWS permissions without hardcoded keys
- GitHub Actions pipeline for build and deployment

## Project structure

```text
secure-ai-ticket-assistant-eks/
├── app/
├── frontend/
├── k8s/
├── scripts/
├── terraform/
├── .github/workflows/
├── Dockerfile
└── README.md
```

## Architecture

User -> ALB Ingress -> EKS Service -> FastAPI Pods -> Bedrock + DynamoDB

## Prerequisites

- AWS account with Bedrock model access enabled in your target region
- AWS CLI configured
- kubectl installed
- eksctl installed
- Helm installed
- Docker installed
- Terraform installed
- GitHub repository for CI/CD

## 1) Run locally first

Install Python dependencies:

```bash
cd secure-ai-ticket-assistant-eks/app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Set env vars:

```bash
export AWS_REGION=us-east-1
export DYNAMODB_TABLE=ai-ticket-history
export BEDROCK_MODEL_ID=amazon.nova-lite-v1:0
export ENABLE_AUTO_CREATE_TABLE=false
```

Run the API:

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

Open another terminal and test:

```bash
curl http://localhost:8000/health

curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"message":"My order is delayed and tracking has not updated.","category":"orders"}'
```

## 2) Build and run with Docker

From the project root:

```bash
docker build -t secure-ai-ticket-assistant:local .

docker run --rm -p 8000:8000 \
  -e AWS_REGION=us-east-1 \
  -e DYNAMODB_TABLE=ai-ticket-history \
  -e BEDROCK_MODEL_ID=amazon.nova-lite-v1:0 \
  secure-ai-ticket-assistant:local
```

## 3) Provision AWS base resources

This Terraform creates:
- ECR repository
- DynamoDB table
- IAM policy for Bedrock + DynamoDB

Commands:

```bash
cd terraform
terraform init
terraform plan
terraform apply -auto-approve
```

Capture outputs:

```bash
terraform output ecr_repository_url
terraform output dynamodb_table_name
terraform output app_policy_arn
```

## 4) Create the EKS cluster

This project keeps EKS creation simple with `eksctl`.

```bash
export AWS_REGION=us-east-1
export CLUSTER_NAME=secure-ai-ticket-eks

eksctl create cluster \
  --name $CLUSTER_NAME \
  --region $AWS_REGION \
  --nodes 2 \
  --node-type t3.medium \
  --managed
```

Confirm:

```bash
aws eks update-kubeconfig --name $CLUSTER_NAME --region $AWS_REGION
kubectl get nodes
```

## 5) Enable OIDC and create IRSA role

EKS requires an OIDC provider for IRSA. Then create a service account role and attach the policy created by Terraform. EKS documents IRSA for assigning IAM permissions to service accounts, so pods can use AWS SDK credentials without embedding static access keys. citeturn687166search2turn687166search8turn687166search14

Associate the OIDC provider:

```bash
eksctl utils associate-iam-oidc-provider \
  --region $AWS_REGION \
  --cluster $CLUSTER_NAME \
  --approve
```

Create the service account IAM role:

```bash
export POLICY_ARN=$(cd terraform && terraform output -raw app_policy_arn)

eksctl create iamserviceaccount \
  --name ai-ticket-sa \
  --namespace ai-ticket \
  --cluster $CLUSTER_NAME \
  --region $AWS_REGION \
  --attach-policy-arn $POLICY_ARN \
  --approve \
  --override-existing-serviceaccounts
```

Get the role ARN:

```bash
kubectl get sa ai-ticket-sa -n ai-ticket -o yaml | grep eks.amazonaws.com/role-arn
```

## 6) Install AWS Load Balancer Controller

AWS recommends the AWS Load Balancer Controller for internet-facing application traffic on EKS, and the controller provisions ALBs from Kubernetes Ingress resources. citeturn687166search1turn687166search4turn687166search13

Install cert-manager if needed by your environment, then install the controller. A common Helm flow is:

```bash
helm repo add eks https://aws.github.io/eks-charts
helm repo update

export ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

curl -O https://raw.githubusercontent.com/kubernetes-sigs/aws-load-balancer-controller/v2.8.1/docs/install/iam_policy.json
aws iam create-policy \
  --policy-name AWSLoadBalancerControllerIAMPolicy \
  --policy-document file://iam_policy.json

eksctl create iamserviceaccount \
  --cluster $CLUSTER_NAME \
  --region $AWS_REGION \
  --namespace kube-system \
  --name aws-load-balancer-controller \
  --attach-policy-arn arn:aws:iam::$ACCOUNT_ID:policy/AWSLoadBalancerControllerIAMPolicy \
  --override-existing-serviceaccounts \
  --approve

helm install aws-load-balancer-controller eks/aws-load-balancer-controller \
  -n kube-system \
  --set clusterName=$CLUSTER_NAME \
  --set serviceAccount.create=false \
  --set serviceAccount.name=aws-load-balancer-controller \
  --set region=$AWS_REGION \
  --set vpcId=$(aws eks describe-cluster --name $CLUSTER_NAME --region $AWS_REGION --query "cluster.resourcesVpcConfig.vpcId" --output text)
```

## 7) Build and push the app image to ECR

```bash
export ECR_REPOSITORY_URL=$(cd terraform && terraform output -raw ecr_repository_url)
aws ecr get-login-password --region $AWS_REGION | docker login --username AWS --password-stdin $(echo $ECR_REPOSITORY_URL | cut -d/ -f1)

docker build -t $ECR_REPOSITORY_URL:latest .
docker push $ECR_REPOSITORY_URL:latest
```

## 8) Render Kubernetes manifests with your real values

Create the namespace first:

```bash
kubectl apply -f k8s/namespace.yaml
```

Export values:

```bash
export ECR_IMAGE_URI=$ECR_REPOSITORY_URL:latest
export IRSA_ROLE_ARN=$(kubectl get sa ai-ticket-sa -n ai-ticket -o jsonpath='{.metadata.annotations.eks\.amazonaws\.com/role-arn}')
export DYNAMODB_TABLE=ai-ticket-history
export BEDROCK_MODEL_ID=amazon.nova-lite-v1:0
```

Render:

```bash
AWS_REGION=$AWS_REGION \
ECR_IMAGE_URI=$ECR_IMAGE_URI \
IRSA_ROLE_ARN=$IRSA_ROLE_ARN \
DYNAMODB_TABLE=$DYNAMODB_TABLE \
BEDROCK_MODEL_ID=$BEDROCK_MODEL_ID \
./scripts/render-k8s.sh
```

## 9) Deploy to EKS

```bash
kubectl apply -f rendered/namespace.yaml
kubectl apply -f rendered/configmap.yaml
kubectl apply -f rendered/serviceaccount.yaml
kubectl apply -f rendered/deployment.yaml
kubectl apply -f rendered/service.yaml
kubectl apply -f rendered/ingress.yaml
kubectl apply -f rendered/hpa.yaml
kubectl apply -f rendered/networkpolicy.yaml
```

Check rollout:

```bash
kubectl get pods -n ai-ticket
kubectl rollout status deployment/ai-ticket-app -n ai-ticket
kubectl get ingress -n ai-ticket
```

When the ALB is ready, copy its DNS name:

```bash
kubectl get ingress ai-ticket-ingress -n ai-ticket
```

Test:

```bash
curl http://YOUR_ALB_DNS/health

curl -X POST http://YOUR_ALB_DNS/ask \
  -H "Content-Type: application/json" \
  -d '{"message":"My payment failed but money was deducted.","category":"payments"}'
```

## 10) GitHub Actions secrets

Add these repository secrets:

- `AWS_GITHUB_ACTIONS_ROLE_ARN`
- `AI_TICKET_IRSA_ROLE_ARN`

Push to `main` to trigger build and deploy.

## Security best practices used here

- Container runs as non-root
- Linux capabilities dropped
- IRSA instead of static AWS keys
- Least-privilege IAM policy for Bedrock and DynamoDB
- ALB ingress instead of direct pod exposure
- Readiness and liveness probes
- Resource requests and limits
- ECR image scanning on push

IRSA lets workloads in a pod use AWS permissions via a Kubernetes service account, and Bedrock runtime inference uses the `InvokeModel` API with the `bedrock:InvokeModel` permission. citeturn687166search2turn687166search0turn687166search3

## Useful verification commands

```bash
kubectl get all -n ai-ticket
kubectl describe ingress ai-ticket-ingress -n ai-ticket
kubectl logs deployment/ai-ticket-app -n ai-ticket
kubectl get hpa -n ai-ticket
aws dynamodb scan --table-name ai-ticket-history --region $AWS_REGION
```

## Cleanup

Delete Kubernetes resources:

```bash
kubectl delete namespace ai-ticket
```

Delete the EKS cluster:

```bash
eksctl delete cluster --name $CLUSTER_NAME --region $AWS_REGION
```

Destroy Terraform resources:

```bash
cd terraform
terraform destroy -auto-approve
```

## Notes

- Bedrock model access must be enabled in the same region you deploy the app.
- The sample app uses a simple support-response prompt; it is intentionally small so the deployment architecture remains the main learning point.
- The frontend is included but the deployment serves the API only; you can later front it with Nginx or a separate static site if you want.
