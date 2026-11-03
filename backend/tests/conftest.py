import os
import sys
from pathlib import Path

# Tests never call the API and use a throwaway database.
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["DATABASE_URL"] = "sqlite:///./data/test_consistency.db"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
