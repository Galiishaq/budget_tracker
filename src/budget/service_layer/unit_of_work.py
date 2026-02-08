from abc import ABC, abstractmethod

from budget.adapters.repository import (
    AbstractBudgetRepository,
    AbstractTransactionRepository,
    AbstractUserRepository,
    FakeBudgetRepository,
    FakeTransactionRepository,
    FakeUserRepository,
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
