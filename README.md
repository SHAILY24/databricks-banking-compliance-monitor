# Banking Transaction Compliance Monitor

A full-stack Databricks app that monitors banking transactions and scores them
for compliance risk. The data layer uses a Medallion (Bronze/Silver/Gold) setup.

> Generic technical demo. Uses synthetic, randomly generated transaction data.
> No real customers, institutions, or production systems are involved.

## Architecture

```
[Raw Feeds] → Bronze → Silver → Gold → [Django API] → [Streamlit UI]
                                            ↓
                                    BPMN Compliance Workflows
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Data Platform | Databricks, Delta Lake, Unity Catalog |
| Pipelines | PySpark, Medallion Architecture (Bronze/Silver/Gold) |
| Backend API | Django + Django REST Framework |
| Workflow Engine | BPMN orchestration via Django (SpiffWorkflow) |
| Frontend UI | Streamlit |
| Deployment | Kubernetes, Docker, GitHub Actions CI/CD |
| Governance | Collibra integration patterns |

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Setup Django backend
cd backend
python manage.py migrate
python manage.py seed_data
python manage.py runserver 8000

# 3. Run Streamlit UI (new terminal)
cd ui
streamlit run app.py

# 4. Run data pipeline (simulated)
python pipelines/run_pipeline.py
```

## Configuration

Copy `.env.example` to `.env` and adjust as needed:

```bash
cp .env.example .env
```

| Variable | Purpose | Default |
|----------|---------|---------|
| `DJANGO_SECRET_KEY` | Django secret key | dev-only fallback |
| `DJANGO_DEBUG` | Django debug mode | `True` |
| `API_BASE` | Django API URL used by the Streamlit UI | `http://localhost:8000/api` |

## Docker Compose

```bash
docker-compose up --build
```

## Project Structure

```
databricks_banking_app/
├── backend/                # Django API + BPMN workflows
│   ├── compliance/         # Django app: models, views, serializers
│   ├── workflows/          # BPMN workflow definitions
│   └── manage.py
├── ui/                     # Streamlit dashboard
│   └── app.py
├── pipelines/              # Medallion architecture pipelines
│   ├── bronze/             # Raw ingestion
│   ├── silver/             # Cleansed & validated
│   ├── gold/               # Aggregated & enriched
│   └── run_pipeline.py
├── k8s/                    # Kubernetes manifests
├── .github/workflows/      # CI/CD
├── Dockerfile.backend
├── Dockerfile.ui
└── docker-compose.yml
```

## License

MIT. See [LICENSE](LICENSE).
