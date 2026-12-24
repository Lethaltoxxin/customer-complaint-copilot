# GUIDE: the whole procedure, step by step

This is a record of what was really done, in order: each tool, each command, what the command causes, what we saw, and how you can check it yourself.

**How to read a step**
- **Command** is what was typed. Run it in PowerShell, inside the project folder, unless the step says otherwise.
- **What it causes** is what changes on the computer.
- **What we saw** is the real result from 25 December 2026.
- **Check it yourself** is a safe way to see the result with your own eyes.

New words are explained the first time they appear. There is also a [word list](#word-list) at the end.

---

# Chapter 1: From raw files to 20 tested answers

## Contents
1. [The big picture](#1-the-big-picture)
2. [Tools we used, and why](#2-tools-we-used-and-why)
3. [Step 1: Check the computer](#step-1-check-the-computer)
4. [Step 2: Find the data](#step-2-find-the-data)
5. [Step 3: Make the project folder and start Git](#step-3-make-the-project-folder-and-start-git)
6. [Step 4: Install the Python packages](#step-4-install-the-python-packages)
7. [Step 5: Download the data](#step-5-download-the-data)
8. [Step 6: Make the databases and the login](#step-6-make-the-databases-and-the-login)
9. [Step 7: Load the data](#step-7-load-the-data)
10. [Follow one real complaint through every table](#follow-one-real-complaint-through-every-table)
11. [Step 8: Answer the 20 questions](#step-8-answer-the-20-questions)
12. [Step 9: Test everything](#step-9-test-everything)
13. [Step 10: Save and publish to GitHub](#step-10-save-and-publish-to-github)
14. [Step 11: Check that all pieces are connected](#step-11-check-that-all-pieces-are-connected)
15. [Power BI: what was done, and how to connect it](#power-bi-what-was-done-and-how-to-connect-it)
16. [Explore the database yourself](#explore-the-database-yourself)
17. [Every command on one page](#every-command-on-one-page)
18. [What each file does](#what-each-file-does)
19. [What broke, and how we found it](#what-broke-and-how-we-found-it)
20. [When something goes wrong](#when-something-goes-wrong)
21. [5 interview questions](#5-interview-questions)
22. [Word list](#word-list)

---

## 1. The big picture

```text
CFPB website             your computer                     your MySQL                        files you can read
------------             -------------                     ----------                        ------------------
3 zip files  --(5)-->    data/raw/*.zip   --(7)-->   staging table  --(7)-->  star schema  --(8)-->  results/ANSWERS.md
                         1,912,770 rows              20,000 rows              20,000 rows            20 answers
                                                                                   |
                                                                                   +--(Stage 2)-->  Power BI
```

The numbers in brackets are the steps below. Each arrow is one command:

| Arrow | Command |
|---|---|
| Website to computer | `python -m copilot.download` |
| Computer to MySQL | `python -m copilot.load` |
| MySQL to answers | `python -m copilot.questions` |

**An everyday picture:** a truck brings mixed boxes to a workshop (download). You put them in the receiving area (staging). You sort the parts into labelled racks and keep a logbook with one line per delivery (star schema). Then the manager asks questions, and you answer from the logbook (SQL).

---

## 2. Tools we used, and why

| Tool | What it is | What it did here |
|---|---|---|
| PowerShell | A window where you type commands to Windows | Ran every command below |
| Python 3.11 | A programming language | Downloading, loading, testing |
| MySQL 8.4 | A **database**: a program that stores information in tables and finds it quickly | Holds the complaints |
| SQL | The language for asking a database questions | Built the tables and answered the 20 questions |
| `mysql-connector-python` | A package that lets Python talk to MySQL | Every Python-to-MySQL step |
| `python-dotenv` | A package that reads the `.env` settings file | Gives the program its password without writing it in the code |
| `pytest` | A package that runs tests | The 34 tests |
| Git | Keeps saved versions of the code | Our history of changes |
| GitHub, and its `gh` command | A website that stores Git projects | Shows the project to recruiters |
| Power BI Desktop | Microsoft's program for charts | Installed and ready; joins in Stage 2 |
| Claude Code | The AI assistant | Wrote the code and ran the commands with your approval |

All of these were free for this stage. Money spent: ₹0.

---

## Step 1: Check the computer

**Why:** to know what is already there, so that we do not install things twice or plan something the computer cannot run.

**Commands**

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, BuildNumber
py -0p
git --version
mysql --version
Get-Service MySQL84
gh auth status
```

| Command | What it causes |
|---|---|
| `Get-CimInstance Win32_OperatingSystem` | Asks Windows for its own name and version |
| `py -0p` | Lists every Python installed, and where |
| `git --version`, `mysql --version` | Prints the version. If the tool is missing, you get an error instead |
| `Get-Service MySQL84` | Shows whether MySQL is running. A **service** is a program that runs quietly in the background |
| `gh auth status` | Shows which GitHub account is signed in |

All of them only read. Nothing changes.

**What we saw:** Windows 11 Home, Python 3.11 and 3.13, MySQL 8.4.9 running, GitHub signed in. Docker and WSL were missing. Stage 2 needs them, and Stage 1 does not.

**What this decided:** we used the MySQL that was already there. We chose Python 3.11 as the one version for the whole project.

---

## Step 2: Find the data

**Why:** the plan needs complaints **with text**, because an AI will read them later. So we checked that the text exists before building anything.

**What was done**
1. Asked the CFPB's live service for two complaints. The CFPB is the US agency that collects these complaints. A service like this is called an **API**: a web address made for programs instead of people.
2. Saw that the answers had no text at all.
3. Searched the news and the CFPB site, and learned that the text was removed in August 2026.
4. Found the [official archive](https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/) with 21 zip files.
5. Read only the **beginning** of 16 of the files, to see how much text each one has without downloading everything.

**A command you can try**

```powershell
curl.exe -s "https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/?size=1&no_aggs=true"
```

`curl.exe` fetches a web address and prints what comes back. `size=1` asks for one complaint. Look through the result: there is a product, a company and a state, but no complaint text.

**What we saw in the files we chose** (counted fully after the download)

| File | All rows | Rows with text |
|---|---|---|
| May 2026 | 619,940 | 17,528 |
| June 2026 | 620,794 | 16,820 |
| July 2026 | 672,036 | 10,002 |
| **Total** | **1,912,770** | **44,350** |

**What this decided:** use May, June and July 2026. They are recent, small (58 MB together), and hold more than double the 20,000 we need. The unused 24,350 can act as "new arrivals" in Stage 2.

---

## Step 3: Make the project folder and start Git

**Commands**

```powershell
New-Item -ItemType Directory -Force C:\Projects\customer-complaint-copilot
git -C C:\Projects\customer-complaint-copilot init -b main
git -C C:\Projects\customer-complaint-copilot rev-parse --show-toplevel
```

| Command | What it causes |
|---|---|
| `New-Item -ItemType Directory` | Makes the folder |
| `git init -b main` | Makes a hidden `.git` folder inside it. From now on Git can save versions here. `main` is the name of the main line of versions, called a **branch** |
| `git rev-parse --show-toplevel` | Prints which folder Git thinks is the project. We check this so that we never upload the wrong folder |

You do **not** need to run these again. They are already done.

**The `.gitignore` file** lists what Git must never save:

| Line | Keeps out |
|---|---|
| `.env` | The database password |
| `data/` | The big raw files |
| `.venv/` | Installed packages, which anyone can install again |

We made this file **before** the first save. A password that is saved once stays in the history, even if you delete it later.

---

## Step 4: Install the Python packages

**Commands**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

| Part | What it causes |
|---|---|
| `py -3.11` | Chooses Python 3.11, not 3.13 |
| `-m venv .venv` | Makes a private copy of Python in the `.venv` folder. This is a **virtual environment**: packages installed here cannot upset your other projects |
| `.\.venv\Scripts\python.exe` | Uses that private Python. Every later command starts with this |
| `-m pip install` | `pip` is Python's installer. It downloads packages |
| `-r requirements.txt` | Reads the shopping list of packages from this file |

**What we saw:** MySQL connector 9.7.0, python-dotenv 1.2.4 and pytest 8.4.2 were installed.

**Two connectors, do not mix them up:** this Python connector (9.7.0) is for our code. Power BI uses a different one, Connector/NET 8.0.32. They are separate programs with similar names.

---

## Step 5: Download the data

**Command**

```powershell
.\.venv\Scripts\python.exe -m copilot.download
```

`-m copilot.download` means "run the file `copilot/download.py`".

**What it causes, in order**
1. Makes the folder `data/raw` if it is missing.
2. For each of the three files, checks whether a good copy is already there. If yes, it skips it.
3. Downloads all three at the same time, each into a temporary `.part` file.
4. Compares the size with the size the website promised.
5. Tests the zip for damage.
6. Only then gives the file its real name. So a half-finished download can never be mistaken for a good one.

**What we saw:** 21.0 MB, 19.6 MB and 17.0 MB, in about 17 seconds.

**Check it yourself**

```powershell
Get-ChildItem data\raw
```

Run the download command again and you will see `already here` three times.

---

## Step 6: Make the databases and the login

**Command**

```powershell
.\.venv\Scripts\python.exe -m copilot.setup_db
```

This runs **once**. You pressed Enter for `root` (MySQL's main admin account) and typed your password.

**What it causes, in order**
1. Signs in to MySQL as admin with the password you typed. The password is held in memory only and is never saved.
2. Looks for an existing database or login with our names. If it finds one, it stops, so that nothing of yours is overwritten.
3. Invents a long random password for the project.
4. Sends MySQL these instructions:

```sql
CREATE DATABASE complaint_copilot;
CREATE DATABASE complaint_copilot_test;
CREATE USER 'copilot_app'@'localhost' IDENTIFIED BY '<random password>';
GRANT ALL PRIVILEGES ON complaint_copilot.*      TO 'copilot_app'@'localhost';
GRANT ALL PRIVILEGES ON complaint_copilot_test.* TO 'copilot_app'@'localhost';
```

| Instruction | What it causes |
|---|---|
| `CREATE DATABASE` | Makes an empty container for tables. One is real, and one is for tests |
| `CREATE USER` | Makes a new login. `@'localhost'` means it works only from this computer |
| `GRANT` | Says what that login may open. Ours can open only these two databases |

It does the same for the address `127.0.0.1`, which is another name for "this computer". The real script also sets the text type to `utf8mb4`, so that every language and emoji is stored correctly.

5. Writes the project's settings to `.env`.
6. Signs in once with the new login, to prove that it works.

**What is in `.env`:** `MYSQL_HOST` (which computer), `MYSQL_PORT` (which door, 3306), `MYSQL_DATABASE`, `MYSQL_USER` and `MYSQL_PASSWORD`. Never share this file. The safe example is `.env.example`.

**Why a separate login?** If this password leaks, your other databases are still locked. Giving a program only what it needs is called **least privilege**.

---

## Step 7: Load the data

**Command**

```powershell
.\.venv\Scripts\python.exe -m copilot.load
```

It takes about 20 seconds. This one command does five jobs.

### Job 1: read the files (`read_rows_with_text`)
It opens each zip without unpacking it to disk, reads it row by row, and keeps only rows that have text. The three files are read at the same time, each by its own **process** (a separate running copy of the program). First it checks that all 16 expected columns are there. If the CFPB changes the layout, it stops with a clear message instead of loading rubbish.

### Job 2: pick 20,000 (`pick_sample`)
It sorts the 44,350 complaints by ID and picks 20,000 at random using **seed** 42. A seed is a starting number for randomness. The same seed always gives the same choice, so anyone who runs this gets our exact 20,000.

### Job 3: fill the waiting room (`sql/01_staging.sql`)
It creates one wide table, `stg_complaint`, and inserts the rows in groups of 1,000. Sending groups is much faster than sending rows one at a time. This table is called **staging**. It keeps the rows as they came, so we can always look back at the original.

The values are sent separately from the instruction:

```python
cursor.executemany("INSERT INTO stg_complaint VALUES (%s, %s, ...)", rows)
```

Each `%s` is an empty slot. MySQL treats what goes in the slot only as text, never as an instruction. So a complaint that contains `DROP TABLE` cannot delete anything. That attack is called **SQL injection**, and one of our tests tries it.

### Job 4: create the empty star (`sql/02_star_schema.sql`)

```text
             dim_date (124 days)
                  |
dim_company --- fact_complaint --- dim_product
  (1,107)         (20,000)           (54)
              /      |       \
      dim_issue  dim_state  dim_response        complaint_text (20,000 long texts)
        (241)      (58)        (24)
```

- **Fact table:** the events. One row is one complaint. What one row means is called the **grain**.
- **Dimension tables:** the descriptions. Which company, product, issue, state, reply and day.
- **Primary key:** a column that identifies each row, like a roll number. For example `complaint_id`.
- **Foreign key:** a column that points to a row in another table. MySQL refuses a pointer to something that does not exist. We have 8 of these links.
- `complaint_text` is separate, so that counting complaints does not drag long letters around.

### Job 5: move the rows into the star (`sql/03_load_star.sql`)
First it fills the dimensions. For companies:

```sql
INSERT INTO dim_company (company_name)
SELECT DISTINCT company FROM stg_complaint ORDER BY company;
```

`SELECT DISTINCT` means "each different value once". So 20,000 rows become 1,107 companies, and MySQL gives each one a number.

Then it fills the fact table. For every complaint it looks up the numbers, using a **join** (matching rows from two tables):

```sql
JOIN dim_company c ON c.company_name = s.company
```

Blank values are saved as `Not given`. Without this, a complaint with no state would find no match and silently disappear from the reports.

**What we saw**

| Table | Rows |
|---|---|
| `stg_complaint` | 20,000 |
| `fact_complaint` | 20,000 |
| `complaint_text` | 20,000 |
| `dim_company` | 1,107 |
| `dim_issue` | 241 |
| `dim_date` | 124 |
| `dim_state` | 58 |
| `dim_product` | 54 |
| `dim_response` | 24 |

**What if you run it twice?** It drops our tables and builds them again, so you get the same result with no doubles. A command that is safe to repeat is called **idempotent**.

---

## Follow one real complaint through every table

Complaint **22788212** from our data. In staging, everything is written out in one wide row:

| received | product | issue | company | state | tag | sent | reply |
|---|---|---|---|---|---|---|---|
| 2026-06-01 | Credit card | Fees or interest | CAPITAL ONE FINANCIAL CORPORATION | TX | Servicemember | 2026-06-02 | Closed with monetary relief |

In `fact_complaint`, the words have become numbers that point to other tables:

| Column | Value | Points to |
|---|---|---|
| `received_date_key` | 20260601 | `dim_date`: 1 June 2026, a Monday |
| `sent_date_key` | 20260602 | `dim_date`: 2 June 2026 |
| `company_key` | 179 | `dim_company`: CAPITAL ONE FINANCIAL CORPORATION |
| `product_key` | 5 | `dim_product`: Credit card, general-purpose |
| `issue_key` | 60 | `dim_issue`: Fees or interest, Problem with fees |
| `state_key` | 49 | `dim_state`: TX |
| `response_key` | 16 | `dim_response`: Closed with monetary relief |
| `is_timely` | 1 | 1 means yes: the company replied on time |
| `is_servicemember` | 1 | 1 means yes |
| `is_older_american` | 0 | 0 means no |
| `days_to_send` | 1 | One day from 1 June to 2 June |
| `text_length` | 1461 | The letter has 1,461 characters |

The words "CAPITAL ONE FINANCIAL CORPORATION" are stored once in the star, not once per complaint. If the name changes, you fix one row.

---

## Step 8: Answer the 20 questions

**Command**

```powershell
.\.venv\Scripts\python.exe -m copilot.questions
```

**What it causes:** it runs each file in `sql/questions/`, one after another, and writes all the answers to [results/ANSWERS.md](results/ANSWERS.md). It only reads from MySQL.

### One question, line by line
Question 7: *which companies reply late most often, among those with at least 30 complaints?*

```sql
SELECT c.company_name, COUNT(*) AS complaints,
       SUM(f.is_timely = 0)                            AS late_replies,
       ROUND(100 * SUM(f.is_timely = 0) / COUNT(*), 1) AS late_percent
FROM fact_complaint f
JOIN dim_company c ON c.company_key = f.company_key
GROUP BY c.company_name
HAVING COUNT(*) >= 30
ORDER BY SUM(f.is_timely = 0) / COUNT(*) DESC, c.company_name
LIMIT 10;
```

Think of MySQL doing it in this order, which is not the order you read it in:

| Order | Line | What it causes |
|---|---|---|
| 1 | `FROM fact_complaint f` | Start with 20,000 complaints. `f` is a short nickname |
| 2 | `JOIN dim_company c ON ...` | Add the company's name to each one |
| 3 | `GROUP BY c.company_name` | Make one pile per company: 1,107 piles |
| 4 | `HAVING COUNT(*) >= 30` | Throw away piles with fewer than 30 complaints |
| 5 | `SELECT ...` | For each pile, count all and count the late ones |
| 6 | `ORDER BY ... DESC` | Put the highest late share first |
| 7 | `LIMIT 10` | Keep the first 10 |

`f.is_timely = 0` gives 1 when the reply was late and 0 when it was not. So adding them up counts the late ones.

**Checking it by hand:** MOHELA has 281 complaints and 222 late replies. 222 ÷ 281 = 79.0%, which is what the table shows.

**Why at least 30?** A company with one complaint and one late reply would score 100% and top the list by luck.

### The other SQL ideas in the 20 questions
| Idea | What it does | See question |
|---|---|---|
| `WITH name AS (...)` | Gives a small result a name, to use in the next step | 2, 5, 6 |
| `LAG(...) OVER` | Looks at the row before, such as last month | 2 |
| `SUM(...) OVER` | A running total | 5 |
| `ROW_NUMBER() OVER (PARTITION BY ...)` | Numbers the rows inside each group, to find each group's number one | 6, 12 |
| `NTILE(4)` | Cuts the rows into four equal parts | 17 |
| `RANK()` | Gives places, with ties sharing a place | 20 |

### Three things the data showed
These describe our sample only.
- **Student loans had the most late replies:** 42.1%. The next product, prepaid cards, had 9.8%.
- **Credit cards got money back most often:** 17.9%, against 0.4% for debt collection.
- **Many letters are copies:** 1,900 of 20,000 share their exact text with another one. In Stage 3, copies could look like a sudden spike.

---

## Step 9: Test everything

**Command**

```powershell
.\.venv\Scripts\python.exe -m pytest
```

**What it causes:** `pytest` finds every function whose name starts with `test_` and runs it. Each one ends in a claim, such as "there are exactly 20,000 rows". If a claim is false, that test fails and shows you why.

| File | Tests | What they check |
|---|---|---|
| `test_load.py` | 7 | Every complaint arrived once. All 20,000 rows, joined back together, equal the original files |
| `test_questions.py` | 21 | Each of the 20 SQL answers equals a second calculation in Python. One more test checks that all 20 exist |
| `test_edge_cases.py` | 6 | Awkward made-up complaints: blank state, two tags, emoji, an SQL injection attempt |

**Why calculate twice?** The Python side reads the original files and never the database. If the SQL joins or counts wrongly, the two disagree.

**Were the tests any good?** All 34 passed the first time, which could also mean that they were weak. So we broke 11 queries on purpose, for example changing `>= 30` to `>= 60`. The checks caught all 11.

**Why a second database?** `test_edge_cases.py` writes made-up rows. It uses `complaint_copilot_test`, so the real data is never touched.

**The first run was on a temporary MySQL.** Before the real login existed, we started a second, empty MySQL on another port, tested everything there and deleted it. Then we ran all 34 again on the real one. The answers were identical.

---

## Step 10: Save and publish to GitHub

**Commands**

```powershell
git add -A
git status --short
git commit -m "Stage 1: ..."
gh repo create customer-complaint-copilot --public --source=. --remote=origin --push
```

| Command | What it causes |
|---|---|
| `git add -A` | Chooses all changed files for the next save, except those in `.gitignore` |
| `git status --short` | Lists what was chosen. We looked for `.env` or `data/` here, and neither was there |
| `git commit -m "..."` | Saves a version on **this computer**, with a message |
| `gh repo create ... --public --push` | Makes a **repository** (an online project folder) on GitHub that anyone can see, and uploads the versions. This is done once |

For later changes, `git push` alone uploads the new versions.

**Commit and push are different.** Commit saves on your computer. Push sends it to GitHub.

**One privacy step:** each commit shows the author's email. We set this project to use GitHub's private "noreply" address, so your real email is not public.

---

## Step 11: Check that all pieces are connected

**Command**

```powershell
.\.venv\Scripts\python.exe -m copilot.check
```

**What it causes:** it tests each link in the chain and only reads. A healthy result looks like this:

```text
OK      Data files: 3 files are present
OK      MySQL login: signed in to MySQL 8.4.9 as copilot_app@127.0.0.1
OK      Files -> MySQL: 20,000 complaints in staging, star and text tables
OK      Star schema links: 8 links between tables are enforced by MySQL
OK      MySQL -> 20 answers: all 20 saved answers match the database right now
OK      Secrets: .env and the data folder are kept out of Git
OK      Computer -> GitHub: GitHub has exactly the same code as this computer

7 of 7 checks passed
```

If you have changed a file and not pushed it yet, the last line says FAILED. That is correct, because GitHub really is behind.

---

## Power BI: what was done, and how to connect it

**Honest status**

| Part | Status |
|---|---|
| Power BI Desktop 2.161.851.0 installed and opening | Done and checked |
| MySQL connector 8.0.32 installed and recognised | Done and checked |
| Power BI reaching MySQL's login screen | Done and checked |
| Our complaint tables loaded into Power BI | **Not done yet** |
| Dashboard with charts and DAX measures | **Not done yet: this is Stage 2** |

So none of the 20 answers came from Power BI. They came from SQL.

### What was done
1. **Checked Power BI.** It was already installed from the Microsoft Store. We opened it, then opened a copy of an existing report to see that charts appear.
2. **Found the missing piece.** Power BI cannot talk to MySQL by itself. It needs Oracle's **MySQL Connector/NET**, a small translator program. It was not installed.
3. **Chose the version.** People report that Power BI stopped recognising versions from 8.0.33 onwards ([Oracle bug 110975](https://bugs.mysql.com/bug.php?id=110975)). So we chose 8.0.32, not the newest one.
4. **Checked the file before installing.** Its **checksum** (a fingerprint of the file) matched the one Oracle publishes, and Oracle's signature was valid.
5. **Installed it.** Windows asked for permission, and you clicked Yes.
6. **Tested it.** Power BI went to the MySQL login screen with no "missing component" error.

**Do not update this connector.** Newer versions may stop working in Power BI. Version 8.0.32 also has a reported security flaw, so use it only for the MySQL on this computer.

**Check it yourself:** this asks Windows which database translators are installed. You should see `MySQL Data Provider`.

```powershell
[System.Data.Common.DbProviderFactories]::GetFactoryClasses() | Where-Object Name -match 'MySQL' | Select-Object Name
```

### How to connect Power BI to our database
These steps follow [Microsoft's instructions](https://learn.microsoft.com/en-us/power-query/connectors/mysql-database). **They have not been tested with our data yet**, so a label may look slightly different on your screen.

**Part A: get the project's password**

```powershell
notepad .env
```

This opens the settings file. Copy what comes after `MYSQL_PASSWORD=`, then close the file without changing it.

**Part B: connect**

| Click or type | What it causes |
|---|---|
| 1. Open Power BI Desktop and start a blank report | An empty page for charts |
| 2. **Home → Get data → More...** | A list of every kind of source |
| 3. Choose **MySQL database**, then **Connect** | Power BI starts the connector |
| 4. Server: `127.0.0.1`. Database: `complaint_copilot`. Then **OK** | It finds MySQL on this computer |
| 5. On the login screen, choose **Database** on the left | "Windows" uses your Windows login, which our MySQL login does not use |
| 6. User name: `copilot_app`. Password: paste it. Then **Connect** | It signs in with the limited login |
| 7. If it says the connection is not encrypted, choose **OK** | Acceptable here, because the data never leaves this computer |

**Part C: choose the tables.** In the **Navigator** window, tick these seven, then click **Load**:

`fact_complaint`, `dim_company`, `dim_date`, `dim_issue`, `dim_product`, `dim_response`, `dim_state`

Leave out `stg_complaint` (the waiting room) and `complaint_text` (long letters that charts do not need). **Load** copies the rows into the Power BI file. This is called **Import**. If MySQL changes later, click **Refresh** to copy them again.

**Part D: check the links.** Open the **Model view** on the left. You should see the star: `fact_complaint` with lines to the six dimension tables.
- If a line is missing, drag the key from the fact table onto the same key in the dimension. For example, drag `company_key` onto `company_key`.
- `dim_date` can have two links, one for the received date and one for the sent date. Power BI lets only one be active. Make `received_date_key` to `date_key` the active one, shown as a solid line. The other is a dashed line.

**Part E: prove the numbers are right before you build charts**

| Make this | It must show |
|---|---|
| A **Card** with `complaint_id`, set to **Count** | 20,000 |
| A **bar chart** with `product` and the count of `complaint_id` | Debt collection at the top, with 6,132 |

A card may shorten 20,000 to "20K", which is the same number. If the numbers differ from [ANSWERS.md](results/ANSWERS.md), a link is wrong. Do not trust any chart until they match.

**What comes in Stage 2:** SQL **views** (saved queries that Power BI can read like tables), **DAX** measures (Power BI's formula language) and the full dashboard.

---

## Explore the database yourself

Open a direct line to MySQL. It asks for the project's password from `.env`.

```powershell
mysql -h 127.0.0.1 -u copilot_app -p complaint_copilot
```

| Part | Meaning |
|---|---|
| `-h 127.0.0.1` | The host: this computer |
| `-u copilot_app` | The user name |
| `-p` | Ask me for the password |
| `complaint_copilot` | The database to open |

Then try these, one at a time. They only read:

```sql
SHOW TABLES;
DESCRIBE fact_complaint;
SELECT * FROM dim_product LIMIT 5;
SELECT COUNT(*) FROM fact_complaint;
SELECT p.product, COUNT(*) FROM fact_complaint f JOIN dim_product p ON p.product_key = f.product_key GROUP BY p.product;
```

Type `exit` to leave. If you break a table by accident, run `python -m copilot.load` again to rebuild everything.

---

## Every command on one page

Each one starts with `.\.venv\Scripts\python.exe`, except the Git ones.

| Command | Reads | Changes | Safe to repeat? |
|---|---|---|---|
| `-m pip install -r requirements.txt` | The package list | `.venv` | Yes |
| `-m copilot.download` | CFPB website | `data/raw` | Yes, skips finished files |
| `-m copilot.setup_db` | Your typed password | MySQL logins, databases, `.env` | It refuses the second time |
| `-m copilot.load` | `data/raw` | All tables in `complaint_copilot` | Yes, rebuilds them |
| `-m copilot.questions` | MySQL | `results/ANSWERS.md` | Yes |
| `-m pytest` | Files and MySQL | Only the test database | Yes |
| `-m copilot.check` | Everything | Nothing | Yes |
| `git commit` | Chosen files | Local history | Yes |
| `git push` | Local history | GitHub | Yes |

---

## What each file does

| File | Job |
|---|---|
| `copilot/config.py` | Settings, and the one place that opens the database |
| `copilot/download.py` | Step 5 |
| `copilot/setup_db.py` | Step 6 |
| `copilot/load.py` | Step 7 |
| `copilot/questions.py` | Step 8 |
| `copilot/check.py` | Step 11 |
| `sql/01_staging.sql` | Creates the waiting-room table |
| `sql/02_star_schema.sql` | Creates the empty star |
| `sql/03_load_star.sql` | Moves rows from staging to the star |
| `sql/questions/` | One file for each question |
| `tests/` | The 34 tests |
| `results/ANSWERS.md` | The 20 answers |
| `requirements.txt` | The list of packages |
| `.env` | Your secret settings. Never uploaded |
| `.env.example` | The same settings with fake values |
| `PROGRESS.md` | What is done and what is next |

---

## What broke, and how we found it

1. **The live data had lost its text.** We asked the live service for "only complaints with text". It gave no error, but it ignored the request. **How we noticed:** the total was the same with and without the filter. **Fix:** we used the official archive. **Lesson:** look at what comes back, not only at whether an error appears.
2. **The newest archive file was no use.** In the part of the August file we looked at, the text column was empty. **Fix:** we compared the files first and chose May to July.
3. **July looks quieter than it was.** The July file has the most rows but the fewest texts. **Lesson:** a falling line on a chart can come from how data was collected, not from real life. Question 2 carries a warning about this.
4. **A small check of ours failed.** A one-line script closed its database connection too early and gave an error. The project itself was fine. **Lesson:** when something fails, find out *which* thing failed before changing anything.

---

## When something goes wrong

| You see | It means | Do this |
|---|---|---|
| `Missing in .env` | The setup has not run | Run `-m copilot.setup_db` |
| `Can't connect to MySQL server` | MySQL is not running | Open the Windows **Services** app, find **MySQL84**, click **Start** |
| `Access denied for user` | Wrong user name or password | Copy the password from `.env` again |
| `Table ... doesn't exist` | The data is not loaded | Run `-m copilot.load` |
| `No module named copilot` | You are in the wrong folder | Run `cd C:\Projects\customer-complaint-copilot` |
| `ANSWERS.md is out of date` | The data or a query changed | Run `-m copilot.questions` |
| Power BI: "requires one or more additional components" | The MySQL connector is missing or was updated | Check that version 8.0.32 is installed |

---

## 5 interview questions
Try each one aloud before you open the answer.

<details><summary>1. What is a star schema, and why did you use one?</summary>

One fact table of events, surrounded by dimension tables that describe them. Report questions become simple: count the facts, group by a dimension. Names are stored once, so they stay consistent.
</details>
<details><summary>2. What is the grain of your fact table, and why does it matter?</summary>

One row per complaint. If the grain is unclear, a join can create extra rows, and every count becomes wrong without an error.
</details>
<details><summary>3. How do you know your SQL answers are right?</summary>

Each one is calculated a second time in Python from the original files, not from the database, and the two must agree. We also broke 11 queries on purpose to confirm that the checks would notice.
</details>
<details><summary>4. What happens if the load runs twice?</summary>

Nothing bad. It rebuilds the tables, so there are no doubles, and the fixed seed picks the same rows. This is called being idempotent.
</details>
<details><summary>5. What can this data NOT tell you?</summary>

Which company is worst. We do not know how many customers each has, people choose whether to complain, and only some complaints have published text.
</details>

---

## Word list

| Word | Meaning |
|---|---|
| API | A web address made for programs instead of people |
| Branch | A line of saved versions in Git. Ours is `main` |
| Checksum | A fingerprint of a file, used to see if it was changed |
| Commit | A saved version of the code on your computer |
| Database | A program that stores information in tables |
| Dimension table | A table that describes events: who, what, where, when |
| Fact table | The table of events. Ours has one row per complaint |
| Foreign key | A column that points to a row in another table |
| Grain | What one row means |
| Idempotent | Safe to run again, with the same result |
| Join | Matching rows from two tables |
| Least privilege | Giving a login only what it needs |
| Port | A numbered door on a computer. MySQL uses 3306 |
| Primary key | A column that identifies each row |
| Push | Sending commits to GitHub |
| Repository | A project stored in Git |
| Schema | The plan of the tables |
| Seed | A starting number that makes a random choice repeatable |
| Service | A program that runs in the background |
| SQL | The language for asking a database questions |
| Staging | A waiting room for raw data |
| Star schema | A fact table with dimension tables around it |
| Virtual environment | A private copy of Python for one project |
