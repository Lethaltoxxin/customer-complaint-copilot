"""Health check: are all the pieces working and connected to each other?

Run:  python -m copilot.check
It only reads. It prints OK or FAILED for each link and never stops at the first problem.
"""
import json
import subprocess
import zipfile

from copilot.config import RAW_DIR, RESULTS_DIR, ROOT, SAMPLE_SIZE, connect
from copilot.download import FILES
from copilot.questions import answer, as_table, question_files


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30)
    if done.returncode:
        raise RuntimeError(done.stderr.strip() or f"git {args[0]} failed")
    return done.stdout.strip()


def query(sql: str) -> list[tuple]:
    connection = connect()
    try:
        cursor = connection.cursor()
        cursor.execute(sql)
        return cursor.fetchall()
    finally:
        connection.close()


def data_files() -> str:
    bad = [name for name in FILES if not zipfile.is_zipfile(RAW_DIR / name)]
    assert not bad, f"missing or damaged: {bad}. Run: python -m copilot.download"
    return f"{len(FILES)} files are present"


def mysql_login() -> str:
    (version, user), = query("SELECT VERSION(), CURRENT_USER()")
    return f"signed in to MySQL {version} as {user}"


def files_to_mysql() -> str:
    (staging, facts, texts), = query(
        "SELECT (SELECT COUNT(*) FROM stg_complaint), (SELECT COUNT(*) FROM fact_complaint), "
        "(SELECT COUNT(*) FROM complaint_text)")
    assert staging == facts == texts >= SAMPLE_SIZE, f"counts differ: {staging}, {facts}, {texts}"
    daily = f" ({facts - SAMPLE_SIZE:,} added by the daily pipeline)" if facts > SAMPLE_SIZE else ""
    return f"{facts:,} complaints in staging, star and text tables{daily}"


def star_links() -> str:
    (links,), = query("SELECT COUNT(*) FROM information_schema.referential_constraints "
                      "WHERE constraint_schema = DATABASE() AND table_name IN ('fact_complaint', 'complaint_text')")
    assert links == 8, f"expected 8 links between tables but found {links}"
    return "8 links between tables are enforced by MySQL"


def mysql_to_answers() -> str:
    saved = (RESULTS_DIR / "ANSWERS.md").read_text(encoding="utf-8")
    connection = connect()
    try:
        old = [p.name for p in question_files() if as_table(*answer(connection, p)) not in saved]
        cursor = connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM fact_complaint")
        total = cursor.fetchone()[0]
    finally:
        connection.close()
    if total > SAMPLE_SIZE:  # the saved answers describe the first 20,000 only
        return "all 20 questions run (the saved answers describe the first load, before the daily complaints)"
    assert not old, f"ANSWERS.md is out of date for {old}. Run: python -m copilot.questions"
    return "all 20 saved answers match the database right now"


def daily_pipeline() -> str:
    runs = query("SELECT run_date, status, rows_loaded, error_text FROM pipeline_run ORDER BY run_id DESC LIMIT 1")
    assert runs, "it has never run. Run: python -m copilot.pipeline.daily --date 2026-05-01"
    day, status, loaded, error = runs[0]
    assert status == "success", f"the last run ({day}) is '{status}': {error}"
    return f"the last run ({day}) loaded {loaded:,} complaints"


def ai_labels() -> str:
    (missing, total), = query("SELECT SUM(l.complaint_id IS NULL), COUNT(*) FROM fact_complaint f LEFT JOIN "
                              "(SELECT DISTINCT complaint_id FROM ai_label) l USING (complaint_id)")
    assert missing == 0, f"{missing:,} of {total:,} complaints have no label. Run: python -m copilot.ai.label"
    return f"all {total:,} complaints have a topic and an urgency"


def policy_search() -> str:
    from copilot.rag.search import search
    found = search("A collection agency wants money for a phone contract I never had")
    assert found and found[0].policy_id == "POL-03", f"expected POL-03 first, got {[h.policy_id for h in found]}"
    return f"the right policy was found: {found[0].policy_id} {found[0].title}"


def api_and_login() -> str:
    from fastapi.testclient import TestClient

    from copilot.api.main import app
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}, "the API cannot reach MySQL"
        assert client.get("/complaints").status_code == 401, "the API shows complaints without a login"
    (users,), = query("SELECT COUNT(*) FROM app_user WHERE is_active")
    return f"it reaches MySQL and refuses visitors without a login ({users} app users)"


def power_bi() -> str:
    folder = ROOT / "powerbi"
    pages = json.loads((folder / "ComplaintCopilot.Report/definition/pages/pages.json").read_text("utf-8"))["pageOrder"]
    tables = (folder / "ComplaintCopilot.SemanticModel/definition/tables").glob("*.tmdl")
    views = [line.split('Item = "')[1].split('"')[0] for path in tables
             for line in path.read_text("utf-8").splitlines() if 'Item = "' in line]
    for view in views:
        query(f"SELECT * FROM {view} LIMIT 1")
    return f"{len(pages)} pages, and all {len(views)} views they need can be read"


def secrets_stay_home() -> str:
    tracked = git("ls-files").splitlines()
    leaked = [f for f in tracked if f == ".env" or f.startswith("data/")]
    assert not leaked, f"private files are in Git: {leaked}"
    git("check-ignore", ".env", "data/raw")
    return ".env and the data folder are kept out of Git"


def github() -> str:
    assert git("rev-parse", "--show-toplevel").lower() == ROOT.as_posix().lower(), "wrong Git folder"
    online = git("ls-remote", "origin", "refs/heads/main").split()
    assert online and online[0] == git("rev-parse", "main"), "GitHub does not have the latest commit"
    assert not git("status", "--porcelain"), "some changes are not committed yet"
    return "GitHub has exactly the same code as this computer"


CHECKS = [("Data files", data_files), ("MySQL login", mysql_login), ("Files -> MySQL", files_to_mysql),
          ("Star schema links", star_links), ("MySQL -> 20 answers", mysql_to_answers),
          ("Daily pipeline", daily_pipeline),
          ("AI labels", ai_labels), ("Policy search", policy_search), ("API and login", api_and_login),
          ("MySQL -> Power BI views", power_bi), ("Secrets", secrets_stay_home), ("Computer -> GitHub", github)]


def main() -> None:
    failed = 0
    for name, check in CHECKS:
        try:
            print(f"OK      {name}: {check()}")
        except (Exception, SystemExit) as error:
            failed += 1
            print(f"FAILED  {name}: {error}")
    print(f"\n{len(CHECKS) - failed} of {len(CHECKS)} checks passed")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
