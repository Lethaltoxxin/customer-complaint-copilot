# Demo script: 5 minutes

**Goal:** the listener should remember one sentence: *"The AI prepares, a person decides, and everything is measured."*

## Before the call (10 minutes)

- [ ] Start the API: `.\.venv\Scripts\python.exe -m uvicorn copilot.api.main:app --port 8000`
- [ ] Start the app in a second window: `.\.venv\Scripts\python.exe -m streamlit run app/Home.py`
- [ ] Log in as a manager. Open one complaint with high urgency, and make sure it has no draft yet
- [ ] Open the Power BI project and click **Refresh**
- [ ] Open the [Actions page](https://github.com/Lethaltoxxin/customer-complaint-copilot/actions) with a green run
- [ ] Run `.\.venv\Scripts\python.exe -m copilot.check` and read every line
- [ ] Close mail and chat windows

## The script

| Time | Show | Say |
|---|---|---|
| 0:00 | README, the diagram | "A bank gets hundreds of complaints a day. People read each one, decide what it is about, and look up the rules. I built a system that prepares this work. A person still decides." |
| 0:40 | Power BI, Overview | "These are 44,350 real public complaints. I will say one thing early: this is an archive that I replay day by day, because the bureau stopped publishing new text in August." |
| 1:10 | Click **Student loan** in the product chart | "4% of all complaints were answered late. For student loans it is 39%. One click shows it." |
| 1:40 | App, Review queue | "Most urgent first. Each label has a reason that a person can read." |
| 2:00 | Open the complaint, click **Make a draft** | "It finds the matching policy first, then writes. The draft names the policy, so I can check it. The policies are made up for this demo." |
| 2:40 | Add "We will refund you $50", click **Approve** | "It stops me: that is a promise of money. The AI is never allowed to write that. A person can, but must confirm." |
| 3:10 | Approve the clean text | "Saved with my name and the time. Nothing is sent." |
| 3:30 | EVALS.md | "The small free model agrees with the form answers in 66% of cases. Guessing gives 19%. When it is unsure it says so, and then a person looks. I also list where it is weak." |
| 4:10 | GitHub Actions, green run | "Every change is tested on clean computers: the data, the login, the Airflow schedule and the Docker containers." |
| 4:40 | README, Honest limits | "Here is what I would not claim yet, and what I would build next for a real team." |

## Questions they may ask

**"Why not just use a large AI for everything?"**
"I start with something small, free and fast, and I measure it. The large model plugs into the same door, with a budget. It has to earn its price."

**"What was the hardest part?"**
"Finding out that the live source had silently stopped sending complaint text. My request still worked, but the filter was ignored. I noticed because I counted, and I moved to the archive."

**"What would you do in the first week at a customer?"**
"Sit next to the people who answer complaints. Count how long each step takes. Then label 200 of their own cases with them, so that we agree on what 'right' means before any AI is switched on."

**"How is 66% useful?"**
"The label sorts the queue, it does not decide anything. For the two thirds where the model is confident, agreement is 76%. The rest is marked for a person."

## If something breaks

- The app does not open: show the screenshots in the README and go on.
- Power BI is slow: do not refresh during the call. The data is already loaded.
- Say it calmly: "Let me show you the monitoring page", and use it.
