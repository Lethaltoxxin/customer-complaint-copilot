# Customer Complaint Copilot

[![CI](https://github.com/Lethaltoxxin/customer-complaint-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/Lethaltoxxin/customer-complaint-copilot/actions/workflows/ci.yml)

Complaints arrive every day. AI labels them and drafts a reply. **A person approves or rejects every draft.** Managers see the results in Power BI.

Built on 44,350 real, public complaints from the US consumer bureau (CFPB). It runs on one laptop and costs nothing to run.

![Overview page of the Power BI dashboard](docs/images/dashboard_overview.jpg)

| Company performance | AI triage |
|---|---|
| ![Late replies and refunds by company](docs/images/dashboard_companies.jpg) | ![Topics, urgency and spike alerts](docs/images/dashboard_triage.jpg) |

## What it does

| Part | What you get | Built with |
|---|---|---|
| Data | A tested star schema, and [20 business questions answered in SQL](results/ANSWERS.md) | MySQL 8.4, Python |
| Daily pipeline | Quality checks, all-or-nothing loading, safe retries, missed days played later | Airflow |
| AI labels | Topic, urgency and spike alerts, [with measured quality](results/EVALS.md) | scikit-learn, Ollama, Claude (optional) |
| Draft replies | Finds the right policy, drafts, checks for risky promises | RAG with TF-IDF |
| Review app | Login, roles, approve, edit, reject, audit log | FastAPI, Streamlit |
| Dashboard | 5 pages, 26 DAX measures, stored as readable text in Git | Power BI |
| Operations | Containers, tests on every push, cost and error monitoring | Docker, GitHub Actions |

## How it fits together

```mermaid
flowchart LR
    subgraph Source
        A[CFPB archive<br/>3 zip files]
    end
    subgraph Pipeline [Daily pipeline: Airflow]
        B[Quality checks] --> C[Load one day]
        C --> D[Label topic<br/>and urgency] --> E[Find spikes]
    end
    subgraph Store [MySQL]
        F[(Staging and<br/>star schema)]
        G[(Labels, drafts,<br/>audit, cost log)]
    end
    subgraph Review
        H[FastAPI<br/>login and roles] --> I[Streamlit app]
        J[Policy search<br/>and drafting] --> H
        I --> K((Person<br/>decides))
    end
    A --> B
    B -. bad rows with reason .-> G
    C --> F
    D --> G
    E --> G
    F --> H
    G --> H
    P[13 made-up policies] --> J
    F --> V[Views] --> W[Power BI]
    G --> V
```

## Results

| What was measured | Result | Compared with |
|---|---:|---|
| Topic label agrees with the consumer's form | **65.9%** (macro F1 0.623) | 18.8% when always guessing the biggest topic |
| The same, when the model is confident (66% of complaints) | **76.0%** | The other 34% are marked for a person |
| Right policy among the top 3, on 2,000 real complaints | **82%** | 62% for the first result alone |
| Prompt-injection attacks stopped | **40 of 40** | The test uses a fake AI that always obeys the attacker |
| 20 business questions | **20 of 20 match** | A second calculation in Python, straight from the files |
| Money spent on AI | **₹0** | |

The first load is 20,000 complaints. The model never saw them in training, and the topic scores come from them. Details: [EVALS.md](results/EVALS.md).

| Review queue | One complaint with its draft |
|---|---|
| ![Review queue, most urgent complaints first](docs/images/app_queue.png) | ![A complaint next to a draft reply that names its policies](docs/images/app_complaint.png) |

In the second picture, the first paragraph of the draft is about transfers, and that does not fit the complaint. This is why a person must approve every reply.

## Honest limits

- **Not live data.** The CFPB [stopped publishing complaint text](https://www.consumerfinance.gov/about-us/newsroom/the-cfpb-to-cease-discretionary-publication-of-complaint-narratives-and-visualizations/) in August 2026. The pipeline **replays** the archive, one day at a time.
- **Silver labels, not truth.** The topic score compares the model with rules on the consumer's own form answers. A set of 200 complaints is ready for hand labelling. Until that is done, no human-checked score is claimed, and urgency has no score at all.
- **Made-up policies.** Example Bank does not exist. Nothing is ever sent to a customer.
- **Not a ranking of companies.** The CFPB says the data is not a statistical sample, and bigger companies have more customers.
- **The paid AI option is switched off** and was tested only with a stand-in. It needs a key and a rupee budget, and it refuses any call that could pass the budget.
- **Sized for a laptop.** A real company would need managed backups, its own login system, a secret store and alerts.

## Run it

**With Docker** (about 4 GB of free memory):

```powershell
copy .env.example .env      # then fill in MYSQL_PASSWORD and APP_SECRET
docker compose up --build -d
docker compose exec api python -m copilot.api.create_user boss --role manager
```

Open http://localhost:8501.

**Without Docker** (Windows, Python 3.11 and MySQL 8.4):

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m copilot.download
.\.venv\Scripts\python.exe -m copilot.setup_db
.\.venv\Scripts\python.exe -m copilot.load
.\.venv\Scripts\python.exe -m copilot.migrate
.\.venv\Scripts\python.exe -m copilot.pipeline.daily --date 2026-05-01
.\.venv\Scripts\python.exe -m copilot.api.create_user boss --role manager
.\.venv\Scripts\python.exe -m uvicorn copilot.api.main:app --port 8000
```

Then, in a second window: `.\.venv\Scripts\python.exe -m streamlit run app/Home.py`

**Dashboard:** open `powerbi/ComplaintCopilot.pbip` and click **Refresh**. Steps are in [Chapter 3 of the guide](GUIDE.md#chapter-3-the-power-bi-dashboard-click-by-click).

## Read more

| Document | For whom |
|---|---|
| [GUIDE.md](GUIDE.md) | Anyone who wants to build this from an empty folder, in simple language |
| [CODE_BOOK.md](docs/CODE_BOOK.md) | Every file, in the order you would type it |
| [DEMO.md](docs/DEMO.md) | A 5-minute demo script |
| [CONTRACT.md](docs/CONTRACT.md) | How the parts connect |
| [MEASURES.md](powerbi/MEASURES.md) | All DAX formulas |
| [PROGRESS.md](PROGRESS.md) | What is done, and what is not |

## The data

Source: [CFPB complaint narratives archive](https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/), files for May, June and July 2026. The files hold 1,912,770 complaints, of which 44,350 have text. The first load takes a repeatable random 20,000. The other 24,350 train the model and feed the daily replay. The CFPB does not verify the stories.
