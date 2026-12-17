import pytest
from streamlit.testing.v1 import AppTest
from docassistant.config import DATA

@pytest.mark.skipif(not (DATA / "chunks.jsonl").exists(), reason="lancer l'ingestion d'abord")
def test_app_answers():
    app = AppTest.from_file("../app/streamlit_app.py", default_timeout=90).run()
    app.chat_input[0].set_value("How to read a TOML file?").run()
    assert not app.exception
    assert any("docs.python.org" in m.value for m in app.markdown)
