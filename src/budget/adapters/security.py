from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from jose import JWTError, jwt

from budget.service_layer.errors import InvalidCredentials


class BcryptHasher:
    def hash(self, raw: str) -> str:
        return bcrypt.hashpw(raw.encode(), bcrypt.gensalt()).decode()

    def verify(self, raw: str, hashed: str) -> bool:
        return bcrypt.checkpw(raw.encode(), hashed.encode())


class JWTIssuer:
    def __init__(self, secret: str, algorithm: str, expiry_minutes: int):
        self._secret = secret
        self._algorithm = algorithm
        self._expiry_minutes = expiry_minutes

    def issue(self, user_id: str) -> str:
        expire = datetime.now(timezone.utc) + timedelta(minutes=self._expiry_minutes)
        payload = {"sub": user_id, "exp": expire}
        return jwt.encode(payload, self._secret, algorithm=self._algorithm)

    def decode(self, token: str) -> Optional[str]:
        try:
            payload = jwt.decode(token, self._secret, algorithms=[self._algorithm])
            return payload.get("sub")
        except JWTError:
            raise InvalidCredentials()
