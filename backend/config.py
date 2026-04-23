from pydantic_settings import BaseSettings
from pathlib import Path

BASE_DIR = Path(__file__).parent

class Settings(BaseSettings):
    app_name: str = "GATE Analyser API"
    version: str = "1.0.0"
    database_url: str = f"sqlite:///{BASE_DIR}/data/gate.db"
    pdf_dir: Path = BASE_DIR / "data" / "pdfs"
    topics_json: Path = BASE_DIR / "data" / "gate_topics.json"

    # GATE paper structure
    aptitude_q_start: int = 1
    aptitude_q_end: int = 10
    cse_q_start: int = 11
    cse_q_end: int = 65

    # 1-mark questions range (CSE section only)
    one_mark_start: int = 11
    one_mark_end: int = 35    # approximate — parsed dynamically per paper
    two_mark_start: int = 36
    two_mark_end: int = 65

    model_config = {"env_file": ".env"}

settings = Settings()
