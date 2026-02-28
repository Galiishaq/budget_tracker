from functools import lru_cache

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from budget.bootstrap import AppContainer, bootstrap
from budget.service_layer.errors import InvalidCredentials
from budget.service_layer.messagebus import MessageBus
from budget.service_layer.unit_of_work import SqlAlchemyUnitOfWork

_bearer = HTTPBearer()


@lru_cache(maxsize=1)
def get_container() -> AppContainer:
    return bootstrap()


def get_bus(container: AppContainer = Depends(get_container)) -> MessageBus:
    return container.bus


def get_uow(container: AppContainer = Depends(get_container)) -> SqlAlchemyUnitOfWork:
    return SqlAlchemyUnitOfWork(container.session_factory)


def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    container: AppContainer = Depends(get_container),
) -> str:
    try:
        user_id = container.token_issuer.decode(credentials.credentials)
    except InvalidCredentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )
    return user_id
