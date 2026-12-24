"""Health check: are all the pieces working and connected to each other?

Run:  python -m copilot.check
It only reads. It prints OK or FAILED for each link and never stops at the first problem.
"""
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
    assert staging == facts == texts == SAMPLE_SIZE, f"counts differ: {staging}, {facts}, {texts}"
    return f"{facts:,} complaints in staging, star and text tables"


def star_links() -> str:
    (links,), = query("SELECT COUNT(*) FROM information_schema.referential_constraints "
                      "WHERE constraint_schema = DATABASE()")
    assert links == 8, f"expected 8 links between tables but found {links}"
    return "8 links between tables are enforced by MySQL"


def mysql_to_answers() -> str:
    saved = (RESULTS_DIR / "ANSWERS.md").read_text(encoding="utf-8")
    connection = connect()
    try:
        old = [p.name for p in question_files() if as_table(*answer(connection, p)) not in saved]
    finally:
        connection.close()
    assert not old, f"ANSWERS.md is out of date for {old}. Run: python -m copilot.questions"
    return "all 20 saved answers match the database right now"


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
          ("Secrets", secrets_stay_home), ("Computer -> GitHub", github)]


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
