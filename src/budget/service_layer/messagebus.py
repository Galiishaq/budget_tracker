from typing import Callable, Union

from budget.domain import commands, events
from budget.service_layer.unit_of_work import AbstractUnitOfWork


Message = Union[commands.Command, events.Event]


class MessageBus:
    def __init__(
        self,
        uow: AbstractUnitOfWork,
        command_handlers: dict[type, Callable],
        event_handlers: dict[type, list[Callable]],
        publish: Callable = None,
    ):
        self.uow = uow
        self._command_handlers = command_handlers
        self._event_handlers = event_handlers
        self._publish = publish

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
        handler = self._command_handlers[type(cmd)]
        return handler(cmd)

    def _handle_event(self, event: events.Event):
        for handler in self._event_handlers.get(type(event), []):
            handler(event)
