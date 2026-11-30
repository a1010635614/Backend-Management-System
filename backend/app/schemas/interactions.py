from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class CommentInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    author_nickname: str | None = Field(default=None, min_length=1, max_length=40)
    author_email: EmailStr | None = Field(default=None, max_length=255)
    content: str = Field(min_length=1, max_length=2000)
    parent_id: int | None = Field(default=None, gt=0)

    @field_validator('author_nickname', 'content', 'author_email', mode='before')
    @classmethod
    def trim(cls, value, info):
        if isinstance(value, str):
            value = value.strip()
            if info.field_name == 'author_email' and not value:
                return None
        return value


class CommentStatusInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: Literal['pending','approved','rejected']
