# Progress

| Stage | What | Status |
|---|---|---|
| 1 | Data, MySQL star schema, 20 questions | Done |
| 2 | Daily Airflow pipeline, quality checks, Power BI dashboard | Done |
| 3 | AI labels, urgency, spike alerts, evals | Done, except the 200 human labels |
| 4 | Draft replies from policies, API, login, review app | Done |
| 5 | Docker, monitoring, injection tests, CI, guide, demo script | Done |

## Only the project owner can do these
- [x] Power BI: type the database password once and click **Refresh** ([Chapter 3](GUIDE.md#chapter-3-the-power-bi-dashboard-click-by-click), Part A)
- [ ] Make a login for the app: `python -m copilot.api.create_user NAME --role manager`
- [ ] Label 200 complaints by hand in the app, then run `python -m copilot.ai.evaluate`
- [ ] Optional: set `ANTHROPIC_API_KEY` and `AI_BUDGET_INR` in `.env` to try the paid AI
- [ ] Optional: install Docker Desktop to run the containers on this computer
- [ ] Answer the quiz at the end of each chapter aloud

## Decisions
| Date | Decision | Why |
|---|---|---|
| 2026-12-25 | Use the CFPB archive for May to July 2026 | The live database no longer has complaint text |
| 2026-12-25 | The pipeline replays archived complaints day by day | New complaints arrive without text |
| 2026-12-25 | Use the MySQL already installed, with a limited login | Free, and other databases stay out of reach |
| 2026-12-25 | Tests build their own copy of the data in a second database | The daily pipeline changes the real one |
| 2026-12-25 | A small local model labels everything. Large AI models are optional | Free, fast, and a fair baseline |
| 2026-12-25 | Urgency uses written rules, not a model | Nobody has labelled the true urgency yet |
| 2026-12-25 | Approving saves a reply but never sends it | A demo must not write to real people |
| 2026-12-25 | Airflow and Docker run on GitHub's computers | They are not installed on this laptop |

## Money
Spent: ₹0. Budget: **not set**, so the program refuses every paid AI call.

## Known limits
- The topic score is measured against rules on the consumer's form, not against human labels. Urgency has no score.
- July has fewer published texts, so monthly totals are not a real trend.
- The topic model learned from the same complaints that the pipeline replays, so labels on replayed days look better than on new letters.
- All policies are made up.
- MySQL connector 8.0.32 for Power BI has a known security flaw. Use it only with the MySQL on this computer.
