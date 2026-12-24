# GUIDE: the project in simple language

## Chapter 1: Getting the data in and asking it questions

### What we built
A program that takes 20,000 real complaints from files, stores them neatly in a database, and answers 20 business questions.

### New words
| Word | Meaning |
|---|---|
| Database | A program that stores information in tables and finds it quickly. Ours is **MySQL**. |
| SQL | The language for asking a database questions. |
| Schema | The plan of the tables: which ones exist and what goes in each. |
| Primary key | A column that identifies each row, like a roll number. No two rows share it. |
| Foreign key | A column that points to a row in another table. MySQL refuses a pointer to nothing. |
| Join | Following those pointers to put two tables back together. |
| Staging | A waiting room where raw data lands before we tidy it. |
| Fact table | The table of events. Ours has one row per complaint. |
| Dimension table | A table that describes the events: which company, product, issue, state or day. |
| Star schema | One fact table in the middle with dimension tables around it. Drawn, it looks like a star. |
| Grain | What one row means. Ours: one complaint. |
| Test | Code that checks other code. |

### Why we built it this way
**An everyday analogy: a workshop store room.** A truck brings mixed boxes. You put them in the receiving area (**staging**). Then you sort parts into labelled racks (**dimensions**) and keep one logbook with a line for each delivery (**fact table**). The logbook does not write out "Bosch Limited, Bengaluru" each time. It writes "supplier 14". It is shorter, and if the name is wrong you correct it in one place.

- **Why staging?** If sorting goes wrong, the original delivery is still there to check.
- **Why a star?** Managers ask "how many, by what?" The fact table gives "how many" and the dimensions give "by what".
- **Why is the long text in its own table?** Counting complaints should not mean dragging long letters around.
- **Why a separate login?** The project's login can open only the project's databases. If it leaks, your other databases are safe.
- **Why a "seed"?** Seed 42 makes the random choice repeatable, so you and a recruiter get the same 20,000 complaints.

### How it works
1. `download.py` gets three zip files and checks that they are not damaged.
2. `load.py` reads about 1.9 million rows, keeps the 44,350 with text, and picks 20,000.
3. The rows go into staging, and SQL then sorts them into the star.
4. `questions.py` runs 20 SQL files and writes the answers.
5. The tests calculate every answer again in Python and compare.

### What each file does
| File | Job |
|---|---|
| `copilot/config.py` | Settings, and the one place that opens the database |
| `copilot/download.py` | Gets the data files |
| `copilot/setup_db.py` | Makes the databases and the limited login, once |
| `copilot/load.py` | Picks the 20,000 and fills the tables |
| `copilot/questions.py` | Runs the 20 questions |
| `copilot/check.py` | Tells you whether all the pieces are connected |
| `sql/01_staging.sql` | The waiting-room table |
| `sql/02_star_schema.sql` | The star's tables |
| `sql/03_load_star.sql` | Moves rows from staging to the star |
| `sql/questions/` | One file per question |
| `tests/` | The checks |
| `.env` | Your secret settings. Never uploaded |
| `.env.example` | The same settings with fake values, safe to upload |

### Three things the data showed
These describe our sample only.
- **Student loans had the most late replies:** 42.1% were late. The next product, prepaid cards, had 9.8%.
- **Credit cards got money back most often:** 17.9%, against 0.4% for debt collection.
- **Many letters are copies:** 1,900 of 20,000 complaints share their exact text with another one. In Stage 3, copies could look like a sudden spike.

### What broke
- **The live data had lost its text.** The CFPB removed it in 2026. The online service still accepted our "only with text" filter, but it ignored it and gave no error. We noticed because the total was the same with and without the filter. We moved to the official archive. **Lesson:** look at what comes back, not only at whether an error appears.
- **The newest archive file was no use.** In the part of the August file we looked at, the text column was empty. We used May to July.
- **July looks quieter than it was.** The July file has 10,002 texts and May has 17,528, although July has more complaints in total. So a drop in July is about which texts were published, not about happier customers.

### 5 interview questions
Try each one aloud before you open the answer.

<details><summary>1. What is a star schema, and why did you use one?</summary>
One fact table of events, surrounded by dimension tables that describe them. Report questions become simple: count the facts, group by a dimension. Names are stored once, so they stay consistent.
</details>
<details><summary>2. What is the grain of your fact table, and why does it matter?</summary>
One row per complaint. If the grain is unclear, a join can create extra rows and every count becomes wrong without an error.
</details>
<details><summary>3. How do you know your SQL answers are right?</summary>
Each one is calculated a second time in Python from the original files, not from the database, and the two must agree. I also broke 11 queries on purpose to confirm the tests would notice.
</details>
<details><summary>4. What happens if the load runs twice?</summary>
Nothing bad. It rebuilds the tables, so there are no doubles, and the fixed seed picks the same rows. This is called being idempotent.
</details>
<details><summary>5. What can this data NOT tell you?</summary>
Which company is worst. We do not know how many customers each has, people choose whether to complain, and only some complaints have published text.
</details>
