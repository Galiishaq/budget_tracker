import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from budget.adapters.notifications import FakeNotifications
from budget.adapters.orm import metadata, start_mappers
from budget.adapters.security import BcryptHasher, JWTIssuer
from budget.entrypoints.app import app
from budget.entrypoints.dependencies import get_bus
from budget.service_layer.messagebus import MessageBus
from budget.service_layer.unit_of_work import SqlAlchemyUnitOfWork


@pytest.fixture(scope="session")
def e2e_engine():
    start_mappers()
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def e2e_client(e2e_engine):
    session_factory = sessionmaker(bind=e2e_engine)
    uow = SqlAlchemyUnitOfWork(session_factory)
    hasher = BcryptHasher()
    token_issuer = JWTIssuer(secret="test-secret", algorithm="HS256", expiry_minutes=60)
    notifications = FakeNotifications()

    bus = MessageBus(
        uow=uow,
        notifications=notifications,
        hasher=hasher,
        token_issuer=token_issuer,
    )

    app.dependency_overrides[get_bus] = lambda: bus
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
