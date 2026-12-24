# Customer Complaint Copilot

A learning project built like a real system: complaints arrive every day, AI labels them and drafts replies, a human approves, and managers see the results.

**Status: Stage 1 of 5.** Data loading, the MySQL star schema and 20 business questions are built. AI, pipeline, app and dashboard are not built yet. See [PROGRESS.md](PROGRESS.md).

## What works today

```mermaid
flowchart LR
    A[CFPB archive<br/>3 zip files] -->|download.py| B[data/raw]
    B -->|load.py<br/>random 20,000 with text| C[(MySQL staging)]
    C -->|SQL| D[(MySQL star schema)]
    D -->|20 SQL files| E[results/ANSWERS.md]
```

- [The 20 questions, with answers](results/ANSWERS.md)
- [The star schema](sql/02_star_schema.sql)
- [GUIDE.md](GUIDE.md): the whole project explained in simple language

## The data, honestly

- Source: the [CFPB complaint narratives archive](https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/), files for May, June and July 2026.
- The CFPB [stopped publishing complaint text](https://www.consumerfinance.gov/about-us/newsroom/the-cfpb-to-cease-discretionary-publication-of-complaint-narratives-and-visualizations/) in August 2026. New complaints have no text, so the daily pipeline in Stage 2 will **replay** archived complaints one day at a time.
- The three files hold 44,350 complaints with text. We use a random but repeatable 20,000.
- This is not a statistical sample of all customers, and the stories are not verified by the CFPB. Counts do not show which company is "worse", because bigger companies have more customers.

## Run it

You need Windows, Python 3.11 and MySQL 8.4.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m copilot.download
.\.venv\Scripts\python.exe -m copilot.setup_db
.\.venv\Scripts\python.exe -m copilot.load
.\.venv\Scripts\python.exe -m copilot.questions
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m copilot.check
```

`setup_db` asks for your MySQL admin password once and does not save it. The project gets its own limited login, stored in `.env`, which Git ignores.

## How it is tested

34 tests. Each of the 20 SQL answers is calculated a second time in plain Python from the original files, and both must agree. Other tests compare every loaded row with its source and load awkward made-up complaints into a separate test database.
