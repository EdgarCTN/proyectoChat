from sqlalchemy import Engine, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User


class UsernameTakenError(Exception):
    pass


class UserRepository:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def create(self, username: str, password_hash: str) -> User:
        user = User(username=username, password_hash=password_hash)
        try:
            with Session(self.engine, expire_on_commit=False) as session, session.begin():
                session.add(user)
        except IntegrityError as error:
            raise UsernameTakenError from error
        return user

    def find_by_username(self, username: str) -> User | None:
        with Session(self.engine) as session:
            return session.scalar(select(User).where(User.username == username))

    def find_by_id(self, user_id: int) -> User | None:
        with Session(self.engine) as session:
            return session.get(User, user_id)

    def revoke_tokens(self, user_id: int) -> None:
        with Session(self.engine) as session, session.begin():
            session.execute(
                update(User).where(User.id == user_id).values(token_version=User.token_version + 1)
            )
