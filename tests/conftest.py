import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from budget.adapters.orm import metadata, start_mappers


@pytest.fixture(scope="session")
def sqlite_engine():
    start_mappers()
    engine = create_engine("sqlite:///:memory:")
    metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def sqlite_session(sqlite_engine):
    SessionFactory = sessionmaker(bind=sqlite_engine)
    session = SessionFactory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def sqlite_session_factory(sqlite_engine):
    return sessionmaker(bind=sqlite_engine)
