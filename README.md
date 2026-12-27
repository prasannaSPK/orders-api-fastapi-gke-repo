
<img width="3358" height="1346" alt="image" src="https://github.com/user-attachments/assets/b3092af4-d674-4fcb-a8f5-26a070c3a9f7" />


# Orders API: FastAPI, PostgreSQL, Docker, GKE and CI/CD

A learning project: a REST API that creates and fetches orders, taken from a laptop to Google Kubernetes Engine (GKE) with an automated pipeline.

```
git push -> tests -> image build -> Artifact Registry -> GKE
```

Replace `YOUR_PROJECT_ID` with your Google Cloud project ID.

## Files
| File | Purpose |
|---|---|
| `main_db.py` | API with validation and `/health` |
| `test_main_db.py` | Tests |
| `requirements.txt`, `Dockerfile` | Image build |
| `compose.yaml` | API and database for local use |
| `api.yaml` | ConfigMap, Deployment and Service |
| `pg.yaml` | PostgreSQL: 1 primary, 2 replicas (CloudNativePG) |
| `.github/workflows/test.yml` | CI/CD pipeline |

## 1. Run with Docker Compose
```bash
docker compose up --build -d
docker compose ps
docker compose logs api
docker compose exec db psql -U postgres -c "SELECT * FROM orders;"
docker compose down        # add -v to delete data
```
API docs: http://localhost:8000/docs

## 2. Run on local Kubernetes (kind)
```bash
brew install kubectl kind
kind create cluster --name lab
docker build -t orders-api:v3 .
kind load docker-image orders-api:v3 --name lab
kubectl apply --server-side -f https://raw.githubusercontent.com/cloudnative-pg/cloudnative-pg/release-1.31/releases/cnpg-1.31.0.yaml
kubectl rollout status deployment -n cnpg-system cnpg-controller-manager
kubectl apply -f pg.yaml
kubectl wait --for=condition=Ready cluster/pg --timeout=600s
sed "s|image: .*orders-api:.*|image: orders-api:v3|" api.yaml | kubectl apply -f -
kubectl port-forward service/api 8000:80
```

## 3. Google Cloud setup
```bash
brew install --cask gcloud-cli
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
gcloud services enable artifactregistry.googleapis.com container.googleapis.com
gcloud artifacts repositories create apps --repository-format=docker --location=us-central1
gcloud auth configure-docker us-central1-docker.pkg.dev
```

Push an image by hand:
```bash
IMAGE=us-central1-docker.pkg.dev/YOUR_PROJECT_ID/apps/orders-api:v6
docker build --platform linux/amd64 -t $IMAGE .
docker push $IMAGE
```

## 4. GKE cluster (uses credit)
```bash
gcloud container clusters create-auto lab --region=us-central1
gcloud container clusters get-credentials lab --region=us-central1
kubectl config current-context
```
Then run the operator and `pg.yaml` commands from section 2.

## 5. CI/CD (GitHub Actions)
On every push, tests run. On `main`, the image is tagged with the commit ID, pushed and deployed. GitHub signs in with Workload Identity Federation, so no key is stored.

One-time setup:
```bash
PROJECT=YOUR_PROJECT_ID
NUMBER=$(gcloud projects describe $PROJECT --format='value(projectNumber)')
REPO=prasannaSPK/orders-api-fastapi-gke-repo
SA=github-deployer@$PROJECT.iam.gserviceaccount.com

gcloud services enable iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com cloudresourcemanager.googleapis.com
gcloud iam service-accounts create github-deployer
for ROLE in roles/artifactregistry.writer roles/container.developer; do
  gcloud projects add-iam-policy-binding $PROJECT --member=serviceAccount:$SA --role=$ROLE
done
gcloud iam workload-identity-pools create github --location=global
gcloud iam workload-identity-pools providers create-oidc repo \
  --location=global --workload-identity-pool=github \
  --issuer-uri=https://token.actions.githubusercontent.com \
  --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository" \
  --attribute-condition="assertion.repository=='$REPO'"
gcloud iam service-accounts add-iam-policy-binding $SA \
  --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/projects/$NUMBER/locations/global/workloadIdentityPools/github/attribute.repository/$REPO"
```

## Useful checks
```bash
kubectl get pods
kubectl logs deployment/api --tail=20
kubectl describe pod POD_NAME
kubectl rollout status deployment/api
git status
git pull --rebase origin main
git push
```

## Problems solved
| Problem | Fix |
|---|---|
| `ImagePullBackOff` | Made sure the image was in the registry and readable |
| Pods restarting, `/health` 404 | Added the endpoint and pushed a new image |
| Invalid workflow YAML | Put the `sed` command under `run: \|` |
| Push rejected | `git pull --rebase`, then push |

## Clean up
```bash
kubectl delete -f pg.yaml
gcloud container clusters delete lab --region=us-central1
gcloud container clusters list
```
Without the cluster, the deploy job fails on new pushes.


___


## Messaging with Google Pub/Sub

A first look at event-driven messaging for the Orders project.

```
publisher -> topic (orders) -> subscription (orders-worker) -> subscriber
```

### Commands
```bash
gcloud services enable pubsub.googleapis.com
gcloud pubsub topics create orders
gcloud pubsub subscriptions create orders-worker --topic=orders
gcloud pubsub topics publish orders --message='{"id": 1, "item": "pizza"}'
gcloud pubsub subscriptions pull orders-worker --auto-ack --limit=5
```

### Key ideas
- A publisher sends messages without waiting for them to be processed
- A subscriber acknowledges a message once it has handled it
- Unacknowledged messages are delivered again
- Delivery can repeat, so processing should be idempotent
- Order isn't guaranteed by default

### Cleanup
```bash
gcloud pubsub subscriptions delete orders-worker
gcloud pubsub topics delete orders
```

### Next steps
Publish from the FastAPI app and add a Python worker

<img width="2082" height="1010" alt="image" src="https://github.com/user-attachments/assets/4658853e-c439-4914-bba0-ff2632ccb33a" />



