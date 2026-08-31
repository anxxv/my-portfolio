from datetime import datetime

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from .database import Base


class Post(Base):
    __tablename__ = "posts"

    id = Column(String, primary_key=True, index=True)  # напр. "post1"
    title = Column(String, nullable=False)
    excerpt = Column(String, nullable=False)
    content_html = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    views = Column(Integer, default=0, nullable=False)

    comments = relationship("Comment", back_populates="post", cascade="all, delete-orphan")
    reactions = relationship("Reaction", back_populates="post", cascade="all, delete-orphan")


class Comment(Base):
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(String, ForeignKey("posts.id"), nullable=False)
    name = Column(String, nullable=False)
    text = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    # Тот же анонимный id браузера, что и у реакций — нужен, чтобы разрешить
    # удалить комментарий только тому, кто его написал.
    client_id = Column(String, nullable=True, index=True)

    post = relationship("Post", back_populates="comments")


class Reaction(Base):
    __tablename__ = "reactions"

    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(String, ForeignKey("posts.id"), nullable=False)
    # Кто поставил реакцию — анонимный идентификатор с фронтенда (например, из localStorage),
    # чтобы можно было снять свою реакцию и не дать поставить одну и ту же дважды.
    client_id = Column(String, nullable=False, index=True)
    type = Column(String, nullable=False)  # "like" | "fire" | "heart"
    created_at = Column(DateTime, default=datetime.utcnow)

    post = relationship("Post", back_populates="reactions")
