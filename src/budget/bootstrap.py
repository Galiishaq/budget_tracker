import inspect
from dataclasses import dataclass
from typing import Callable

from budget import config
from budget.adapters import notifications, orm
from budget.adapters.redis_eventpublisher import RedisEventPublisher, create_redis_client
from budget.adapters.security import BcryptHasher, JWTIssuer
from budget.domain import commands, events
from budget.service_layer import handlers
from budget.service_layer import messagebus
from budget.service_layer.unit_of_work import AbstractUnitOfWork, SqlAlchemyUnitOfWork, create_session_factory


@dataclass
class AppContainer:
    bus: messagebus.MessageBus
    token_issuer: JWTIssuer
    session_factory: object


def inject_dependencies(handler: Callable, dependencies: dict) -> Callable:
    params = inspect.signature(handler).parameters
    deps = {name: dep for name, dep in dependencies.items() if name in params}
    return lambda message: handler(message, **deps)


def bootstrap(
    start_orm: bool = True,
    uow: AbstractUnitOfWork = None,
    db_url: str = None,
    redis_url: str = None,
    _notifications=None,
    _hasher=None,
    _token_issuer=None,
    _publish=None,
) -> AppContainer:
    if start_orm:
        orm.start_mappers()

    if uow is None:
        db_url = db_url or config.get_postgres_uri()
        uow = SqlAlchemyUnitOfWork(create_session_factory(db_url))

    hasher = _hasher or BcryptHasher()
    token_issuer = _token_issuer or JWTIssuer(
        secret=config.get_jwt_secret(),
        algorithm=config.get_jwt_algorithm(),
        expiry_minutes=config.get_jwt_expiry_minutes(),
    )
    notifier = _notifications or notifications.SmtpNotifications(
        host=config.get_smtp_host(),
        port=config.get_smtp_port(),
        from_addr=config.get_smtp_from(),
    )

    if _publish is not None:
        publish_fn = _publish
    else:
        redis_url = redis_url or config.get_redis_url()
        publisher = RedisEventPublisher(create_redis_client(redis_url))
        publish_fn = publisher.publish

    dependencies = {
        "uow": uow,
        "notifications": notifier,
        "hasher": hasher,
        "token_issuer": token_issuer,
        "publish": publish_fn,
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

    bus = messagebus.MessageBus(
        uow=uow,
        command_handlers=injected_command_handlers,
        event_handlers=injected_event_handlers,
        publish=publish_fn,
    )

    session_factory = getattr(uow, "session_factory", None)
    return AppContainer(bus=bus, token_issuer=token_issuer, session_factory=session_factory)
