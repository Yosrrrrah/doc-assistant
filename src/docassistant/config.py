import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
DATA = ROOT / "data"
VERSIONS = ("3.12", "3.13")
DEFAULT_VERSION = "3.13"
USE_DENSE = os.getenv("USE_DENSE", "1") == "1"
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")
EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
COLLECTION = "docs_multi"
