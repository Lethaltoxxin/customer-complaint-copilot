# Progress

| Stage | What | Status |
|---|---|---|
| 1 | Data, MySQL star schema, 20 questions | Built and tested, quiz in progress |
| 2 | Daily Airflow pipeline, Power BI dashboard | Not started |
| 3 | AI labels, spike alerts, evals | Not started |
| 4 | Drafted replies (RAG) and the app | Not started |
| 5 | Docker, monitoring, security tests, demo | Not started |

## Stage 1 checklist
- [x] Project folder with its own Git history
- [x] Archive files downloaded and checked
- [x] Loading code, star schema and 20 questions written
- [x] All 34 tests pass on a temporary, empty MySQL server
- [x] 11 queries broken on purpose, and the tests noticed every one
- [x] Project login created on the real MySQL
- [x] 20,000 complaints loaded into the real MySQL, and all 34 tests pass there
- [ ] Quiz passed

## Decisions
| Date | Decision | Why |
|---|---|---|
| 2026-12-25 | Use the CFPB archive for May to July 2026 | The live database no longer has complaint text |
| 2026-12-25 | Stage 2 will replay archived complaints day by day | New complaints arrive without text |
| 2026-12-25 | Use the MySQL already installed, with a limited login | Free, and other databases stay out of reach |

## Money
Spent: ₹0. Budget: **not set yet**, so no paid calls are allowed.

## Known limits
- July has fewer published texts, so monthly totals are not a real trend.
- Docker and WSL (Linux inside Windows) are not installed. Stage 2 needs them.
- Memory is tight: 15.3 GB in total.
