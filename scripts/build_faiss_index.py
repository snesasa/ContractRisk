import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app.database.session import SessionLocal
from backend.app.retrieval.faiss_retriever import FaissClauseRetriever


def main():
    db = SessionLocal()
    try:
        retriever = FaissClauseRetriever()
        count = retriever.build_index_from_db(db)
        print(f"Successfully built FAISS index with {count} vectors.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
