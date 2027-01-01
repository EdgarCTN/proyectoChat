from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.dependencies import get_current_user, get_history_repository
from app.models.history import Conversation, Message
from app.models.user import User
from app.repositories.history import HistoryRepository
from app.schemas.history import ConversationResponse, MessageResponse

router = APIRouter(prefix="/api/conversations", tags=["history"])

CurrentUser = Annotated[User, Depends(get_current_user)]
History = Annotated[HistoryRepository, Depends(get_history_repository)]


@router.get("", response_model=list[ConversationResponse])
def list_conversations(
    user: CurrentUser, history: History, connection_id: int | None = None
) -> list[Conversation]:
    # Sin connection_id se listan las de la demo
    return history.list_conversations(user.id, connection_id)


@router.get("/{conversation_id}/messages", response_model=list[MessageResponse])
def list_messages(conversation_id: int, user: CurrentUser, history: History) -> list[Message]:
    return history.list_messages(user.id, conversation_id)
