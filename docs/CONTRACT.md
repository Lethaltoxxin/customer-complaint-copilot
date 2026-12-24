# How the parts fit together

One rule per part, so that parts built separately still connect.

| Part | Folder | Reads | Writes |
|---|---|---|---|
| Load | `copilot/load.py` | `data/raw` | staging, star, `vw_*` views |
| Pipeline | `copilot/pipeline/`, `dags/` | `data/raw` (the unused archive complaints) | staging and star (adds rows), `pipeline_run`, `quality_result`, `rejected_row` |
| AI | `copilot/ai/` | star, `complaint_text`, `human_label` | `ai_label`, `spike_alert`, `ai_call`, `results/EVALS.md` |
| Replies | `copilot/rag/`, `policies/` | `complaint_text`, `ai_label`, `policies/*.md` | `reply_draft`, `ai_call` |
| API | `copilot/api/` | everything above | `reply_draft` decisions, `human_label`, `app_user`, `audit_log`, `app_error` |
| App | `app/` | the API only, never MySQL | nothing directly |
| Monitoring | `copilot/monitor.py` | `ai_call`, `app_error`, `pipeline_run`, `quality_result` | nothing |

## Shared names
- Topics: `fraud_or_scam`, `billing_or_purchase_dispute`, `debt_not_owed`, `debt_collection_conduct`, `credit_report_error`, `account_access_or_management`, `fees_or_interest`, `payment_or_loan_servicing`, `application_or_approval`, `other`
- Urgency: `low`, `medium`, `high`
- AI providers: `baseline` (free, small model trained here), `ollama` (free, runs on this computer), `claude` (paid, off unless a key and a budget are both set)

## Python functions other parts may call
- `copilot.config.connect(database=None)` opens MySQL
- `copilot.migrate.migrate(connection)` creates the app tables
- `copilot.ai.provider.complete_json(connection, purpose, system, user, schema, provider, max_tokens=600) -> dict` asks an AI model and logs the call in `ai_call`; raises `ProviderError`, or `BudgetError` before any call that could pass the budget. It commits on the connection it gets, so call it before writing your own rows
- `copilot.ai.provider.model_name(provider) -> str` gives the model that a provider uses
- `copilot.ai.label_sheet.label_ids() -> list[int]` gives the one shared, ordered list of 200 complaints to label by hand
- `copilot.ai.label.label_new(connection, provider="baseline", limit=None) -> int` labels complaints that have no label yet
- `copilot.ai.spikes.find_spikes(connection, up_to=None) -> int` saves spike alerts and returns how many are new; label the complaints first
- `copilot.rag.search.search(text, topic=None, top_k=3) -> list[PolicyHit]` finds policies (`policy_id`, `title`, `text`, `score`)
- `copilot.rag.draft.draft_reply(connection, complaint_id, provider="baseline") -> int` saves a draft and returns its `draft_id`
- `copilot.pipeline.daily.run_day(connection, run_date) -> dict` processes one day
- `copilot.monitor.summary(connection) -> dict` totals for cost, errors, runs and quality

## Settings in `.env`
`MYSQL_*`, `APP_SECRET` (signs logins), `ANTHROPIC_API_KEY` (optional), `AI_BUDGET_INR` (no paid call without it), `OLLAMA_URL`, `OLLAMA_MODEL`, `API_URL`
