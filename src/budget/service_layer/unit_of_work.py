from abc import ABC, abstractmethod

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from budget.adapters.repository import (
    AbstractBudgetRepository,
    AbstractTransactionRepository,
    AbstractUserRepository,
    FakeBudgetRepository,
    FakeTransactionRepository,
    FakeUserRepository,
    SqlAlchemyBudgetRepository,
    SqlAlchemyTransactionRepository,
    SqlAlchemyUserRepository,
)


class AbstractUnitOfWork(ABC):
    users: AbstractUserRepository
    transactions: AbstractTransactionRepository
    budgets: AbstractBudgetRepository

    def __enter__(self) -> "AbstractUnitOfWork":
        return self

    def __exit__(self, *args):
        self.rollback()

    def commit(self):
        self._commit()

    def collect_new_events(self):
        for aggregate in (
            *self.users.seen,
            *self.transactions.seen,
            *self.budgets.seen,
        ):
            while aggregate.events:
                yield aggregate.events.pop(0)

    @abstractmethod
    def _commit(self): ...

    @abstractmethod
    def rollback(self): ...


class FakeUnitOfWork(AbstractUnitOfWork):
    def __init__(self):
        self.users = FakeUserRepository()
        self.transactions = FakeTransactionRepository()
        self.budgets = FakeBudgetRepository()
        self.committed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def _commit(self):
        self.committed = True

    def rollback(self):
        pass


class SqlAlchemyUnitOfWork(AbstractUnitOfWork):
    def __init__(self, session_factory):
        self.session_factory = session_factory

    def __enter__(self):
        self.session: Session = self.session_factory()
        self.users = SqlAlchemyUserRepository(self.session)
        self.transactions = SqlAlchemyTransactionRepository(self.session)
        self.budgets = SqlAlchemyBudgetRepository(self.session)
        return super().__enter__()

    def __exit__(self, *args):
        super().__exit__(*args)
        self.session.close()

    def _commit(self):
        self.session.commit()

    def rollback(self):
        self.session.rollback()


def create_session_factory(db_url: str):
    engine = create_engine(db_url)
    return sessionmaker(bind=engine)
