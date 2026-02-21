from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr

from budget.domain.commands import AuthenticateUser, RegisterUser
from budget.entrypoints.dependencies import get_bus
from budget.service_layer.errors import InvalidCredentials, InvalidEmail
from budget.service_layer.messagebus import MessageBus

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, bus: MessageBus = Depends(get_bus)):
    try:
        bus.handle(RegisterUser(email=body.email, password=body.password))
    except InvalidEmail as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return {"detail": "registered"}


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, bus: MessageBus = Depends(get_bus)):
    try:
        results = bus.handle(AuthenticateUser(email=body.email, password=body.password))
        token = results[0]
    except InvalidCredentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    return TokenResponse(access_token=token)
