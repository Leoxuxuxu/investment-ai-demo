from uuid import uuid4

from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, Session, mapped_column

from src.repositories.database import Base, engine


SEARCH_VERSION = "keyword-search-v1"


class RetrievalRun(Base):
    __tablename__ = "retrieval_runs"

    request_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    username: Mapped[str] = mapped_column(String(128))
    document_ids: Mapped[list[str]] = mapped_column(JSON)
    version: Mapped[str] = mapped_column(String(64))


class SearchFeedback(Base):
    __tablename__ = "search_feedback"

    feedback_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    source_request_id: Mapped[str] = mapped_column(
        ForeignKey("retrieval_runs.request_id"), index=True
    )
    rating: Mapped[int]
    category: Mapped[str] = mapped_column(String(32))
    description: Mapped[str] = mapped_column(String(300))


def save_retrieval(request_id, username, documents):
    with Session(engine) as session, session.begin():
        session.add(RetrievalRun(
            request_id=request_id,
            username=username,
            document_ids=[doc["document_id"] for doc in documents],
            version=SEARCH_VERSION,
        ))


def save_feedback(source_request_id, username, rating, category, description):
    with Session(engine) as session, session.begin():
        run = session.get(RetrievalRun, source_request_id)

        if run is None or run.username != username:
            return None

        feedback_id = uuid4().hex
        session.add(SearchFeedback(
            feedback_id=feedback_id,
            source_request_id=source_request_id,
            rating=rating,
            category=category,
            description=description,
        ))
        return {
            "feedback_id": feedback_id,
            "source_request_id": source_request_id,
            "version": run.version,
        }


if __name__ == "__main__":
    Base.metadata.create_all(
        engine,
        tables=[RetrievalRun.__table__, SearchFeedback.__table__],
    )