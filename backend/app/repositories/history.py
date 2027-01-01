from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.models.history import Conversation, Message


class ConversationNotFoundError(Exception):
    pass


class ConversationMismatchError(Exception):
    pass


class HistoryRepository:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def get(self, user_id: int, conversation_id: int) -> Conversation:
        # Filtrar también por usuario impide leer conversaciones ajenas cambiando el número
        query = select(Conversation).where(
            Conversation.id == conversation_id, Conversation.user_id == user_id
        )
        with Session(self.engine) as session:
            conversation = session.scalar(query)
        if conversation is None:
            raise ConversationNotFoundError
        return conversation

    def list_conversations(
        self, user_id: int, connection_id: int | None = None, limit: int = 50
    ) -> list[Conversation]:
        query = (
            select(Conversation)
            .where(Conversation.user_id == user_id, Conversation.connection_id == connection_id)
            .order_by(Conversation.id.desc())
            .limit(limit)
        )
        with Session(self.engine) as session:
            return list(session.scalars(query))

    def list_messages(self, user_id: int, conversation_id: int) -> list[Message]:
        self.get(user_id, conversation_id)
        query = (
            select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id)
        )
        with Session(self.engine) as session:
            return list(session.scalars(query))

    def save(
        self,
        user_id: int,
        conversation_id: int | None,
        question: str,
        sql: str | None,
        explanation: str,
        connection_id: int | None = None,
    ) -> int:
        with Session(self.engine) as session, session.begin():
            if conversation_id is None:
                conversation = Conversation(
                    user_id=user_id, title=question[:80], connection_id=connection_id
                )
                session.add(conversation)
                session.flush()
                conversation_id = conversation.id
            session.add(
                Message(
                    conversation_id=conversation_id,
                    question=question,
                    sql=sql,
                    explanation=explanation,
                )
            )
        return conversation_id
