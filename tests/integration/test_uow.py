from datetime import date
from decimal import Decimal
from uuid import uuid4

from budget.domain.model import Budget, Transaction, User
from budget.service_layer.unit_of_work import SqlAlchemyUnitOfWork


class FakeHasher:
    def hash(self, raw): return f"hashed:{raw}"
    def verify(self, raw, hashed): return hashed == f"hashed:{raw}"


def test_uow_can_add_and_retrieve_user(sqlite_session_factory):
    uow = SqlAlchemyUnitOfWork(sqlite_session_factory)
    with uow:
        user = User.create("uow@b.com", "pass", FakeHasher())
        user.events.clear()
        uow.users.add(user)
        uow.commit()

    with uow:
        found = uow.users.get_by_email("uow@b.com")
        assert found is not None


def test_uow_rolls_back_on_error(sqlite_session_factory):
    uow = SqlAlchemyUnitOfWork(sqlite_session_factory)
    try:
        with uow:
            user = User.create("rollback@b.com", "pass", FakeHasher())
            user.events.clear()
            uow.users.add(user)
            raise Exception("abort")
    except Exception:
        pass

    with uow:
        assert uow.users.get_by_email("rollback@b.com") is None


def test_uow_rolls_back_uncommitted_changes(sqlite_session_factory):
    uow = SqlAlchemyUnitOfWork(sqlite_session_factory)
    with uow:
        user = User.create("nocommit@b.com", "pass", FakeHasher())
        user.events.clear()
        uow.users.add(user)
        # no commit

    with uow:
        assert uow.users.get_by_email("nocommit@b.com") is None


def test_uow_collects_events_after_commit(sqlite_session_factory):
    uow = SqlAlchemyUnitOfWork(sqlite_session_factory)
    uid = uuid4()
    with uow:
        tx = Transaction.record(
            user_id=uid, amount=Decimal("50"),
            type="expense", category="food", date=date(2026, 4, 1),
        )
        uow.transactions.add(tx)
        uow.commit()

    events = list(uow.collect_new_events())
    assert len(events) == 1  # TransactionRecorded; message bus would consume this


def test_uow_transaction_isolation(sqlite_session_factory):
    uow1 = SqlAlchemyUnitOfWork(sqlite_session_factory)
    uow2 = SqlAlchemyUnitOfWork(sqlite_session_factory)

    with uow1:
        user = User.create("iso@b.com", "pass", FakeHasher())
        user.events.clear()
        uow1.users.add(user)
        uow1.commit()

    with uow2:
        found = uow2.users.get_by_email("iso@b.com")
        assert found is not None
