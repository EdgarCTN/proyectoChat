from typing import Annotated

from pydantic import BaseModel, StringConstraints


class QuestionRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
