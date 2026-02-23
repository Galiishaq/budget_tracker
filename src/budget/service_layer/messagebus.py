import inspect
from typing import Callable, Union

from budget.domain import commands, events
from budget.service_layer import handlers
from budget.service_layer.unit_of_work import AbstractUnitOfWork


Message = Union[commands.Command, events.Event]


COMMAND_HANDLERS: dict[type, Callable] = {
    commands.RegisterUser:          handlers.register_user,
    commands.AuthenticateUser:      handlers.authenticate_user,
    commands.RecordTransaction:     handlers.record_transaction,
    commands.CategoriseTransaction: handlers.categorise_transaction,
    commands.UpdateTransaction:     handlers.update_transaction,
    commands.DeleteTransaction:     handlers.delete_transaction,
    commands.SetBudget:             handlers.set_budget,
    commands.AdjustBudget:          handlers.adjust_budget,
}

EVENT_HANDLERS: dict[type, list[Callable]] = {
    events.UserRegistered:          [handlers.send_welcome_email],
    events.TransactionRecorded:     [handlers.check_budget_threshold],
    events.BudgetThresholdBreached: [handlers.notify_user_of_breach],
}


def inject_and_call(handler: Callable, message, dependencies: dict):
    params = inspect.signature(handler).parameters
    kwargs = {name: dep for name, dep in dependencies.items() if name in params}
    return handler(message, **kwargs)


class MessageBus:
    def __init__(self, uow: AbstractUnitOfWork, notifications, hasher, token_issuer, publish=None):
        self.uow = uow
        self._publish = publish
        self.dependencies = {
            "uow": uow,
            "notifications": notifications,
            "hasher": hasher,
            "token_issuer": token_issuer,
        }

    def handle(self, message: Message):
        self.queue = [message]
        results = []
        while self.queue:
            msg = self.queue.pop(0)
            if isinstance(msg, commands.Command):
                result = self._handle_command(msg)
                results.append(result)
            elif isinstance(msg, events.Event):
                self._handle_event(msg)
            new_events = list(self.uow.collect_new_events())
            self.queue.extend(new_events)
            if self._publish:
                for event in new_events:
                    self._publish(event)
        return results

    def _handle_command(self, cmd: commands.Command):
        handler = COMMAND_HANDLERS[type(cmd)]
        return inject_and_call(handler, cmd, self.dependencies)

    def _handle_event(self, event: events.Event):
        for handler in EVENT_HANDLERS.get(type(event), []):
            inject_and_call(handler, event, self.dependencies)
