from budget import config
from budget.adapters import notifications, orm
from budget.adapters.redis_eventpublisher import RedisEventPublisher, create_redis_client
from budget.adapters.security import BcryptHasher, JWTIssuer
from budget.service_layer import messagebus
from budget.service_layer.unit_of_work import SqlAlchemyUnitOfWork, create_session_factory


def bootstrap(
    db_url: str = None,
    redis_url: str = None,
    start_orm: bool = True,
) -> messagebus.MessageBus:
    if start_orm:
        orm.start_mappers()

    db_url = db_url or config.get_postgres_uri()
    session_factory = create_session_factory(db_url)
    uow = SqlAlchemyUnitOfWork(session_factory)

    hasher = BcryptHasher()
    token_issuer = JWTIssuer(
        secret=config.get_jwt_secret(),
        algorithm=config.get_jwt_algorithm(),
        expiry_minutes=config.get_jwt_expiry_minutes(),
    )
    notifier = notifications.SmtpNotifications(
        host=config.get_smtp_host(),
        port=config.get_smtp_port(),
        from_addr=config.get_smtp_from(),
    )

    redis_url = redis_url or config.get_redis_url()
    redis_client = create_redis_client(redis_url)
    publisher = RedisEventPublisher(redis_client)

    return messagebus.MessageBus(
        uow=uow,
        notifications=notifier,
        hasher=hasher,
        token_issuer=token_issuer,
        publish=publisher.publish,
    )
