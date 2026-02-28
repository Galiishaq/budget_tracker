import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from budget.adapters.notifications import FakeNotifications
from budget.adapters.orm import metadata, start_mappers
from budget.adapters.security import BcryptHasher, JWTIssuer
from budget.bootstrap import AppContainer, inject_dependencies
from budget.domain import commands, events
from budget.entrypoints.app import app
from budget.entrypoints.dependencies import get_container
from budget.service_layer import handlers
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
    notifier = FakeNotifications()

    dependencies = {
        "uow": uow,
        "notifications": notifier,
        "hasher": hasher,
        "token_issuer": token_issuer,
        "publish": lambda e: None,
    }

    injected_command_handlers = {
        command_type: inject_dependencies(handler, dependencies)
        for command_type, handler in {
            commands.RegisterUser:          handlers.register_user,
            commands.AuthenticateUser:      handlers.authenticate_user,
            commands.RecordTransaction:     handlers.record_transaction,
            commands.CategoriseTransaction: handlers.categorise_transaction,
            commands.UpdateTransaction:     handlers.update_transaction,
            commands.DeleteTransaction:     handlers.delete_transaction,
            commands.SetBudget:             handlers.set_budget,
            commands.AdjustBudget:          handlers.adjust_budget,
        }.items()
    }

    injected_event_handlers = {
        event_type: [inject_dependencies(h, dependencies) for h in handler_list]
        for event_type, handler_list in {
            events.UserRegistered:          [handlers.send_welcome_email],
            events.TransactionRecorded:     [handlers.check_budget_threshold],
            events.BudgetThresholdBreached: [handlers.notify_user_of_breach],
        }.items()
    }

    bus = MessageBus(
        uow=uow,
        command_handlers=injected_command_handlers,
        event_handlers=injected_event_handlers,
        publish=lambda e: None,
    )

    container = AppContainer(bus=bus, token_issuer=token_issuer, session_factory=session_factory)
    app.dependency_overrides[get_container] = lambda: container
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
