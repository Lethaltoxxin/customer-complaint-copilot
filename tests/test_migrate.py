"""The login secret must be made once, and an existing one must never change."""
from copilot.migrate import add_secret


def test_secret_is_added_once_and_the_rest_stays(tmp_path):
    env = tmp_path / ".env"
    env.write_text("MYSQL_USER=someone", encoding="utf-8")  # no line break at the end, on purpose
    assert add_secret(env)
    first = env.read_text(encoding="utf-8")
    assert first.splitlines()[0] == "MYSQL_USER=someone"
    assert len(first.splitlines()[1]) == len("APP_SECRET=") + 64
    assert not add_secret(env)
    assert env.read_text(encoding="utf-8") == first
