from datetime import datetime
from typing import Dict, List

from pydantic import BaseModel, Field


class CommentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    text: str = Field(min_length=1, max_length=2000)
    client_id: str = Field(min_length=1, max_length=100)


class CommentOut(BaseModel):
    id: int
    name: str
    text: str
    created_at: datetime
    is_mine: bool = False

    class Config:
        from_attributes = True


class ReactionCreate(BaseModel):
    client_id: str = Field(min_length=1, max_length=100)
    type: str = Field(pattern="^(like|fire|heart)$")


class ReactionSummary(BaseModel):
    counts: Dict[str, int]
    my_reactions: List[str]


class PostSummary(BaseModel):
    id: str
    title: str
    excerpt: str
    created_at: datetime
    views: int

    class Config:
        from_attributes = True


class PostDetail(BaseModel):
    id: str
    title: str
    excerpt: str
    content_html: str
    created_at: datetime
    views: int
    comments: List[CommentOut] = []
    reaction_counts: Dict[str, int] = {}

    class Config:
        from_attributes = True
