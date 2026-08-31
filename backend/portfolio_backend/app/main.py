from collections import Counter
from typing import List

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from . import models, schemas
from .database import Base, engine, get_db

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Portfolio Blog API")

# На проде замени "*" на конкретный домен фронтенда (например, https://annee.dev)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

REACTION_TYPES = ("like", "fire", "heart")


def seed_data(db: Session):
    if db.query(models.Post).first():
        return
    post = models.Post(
        id="post1",
        title="Почему я собираю портфолио как граф, а не как список",
        excerpt="Первая запись в блоге — о том, зачем нужен именно такой формат сайта и что будет дальше.",
        content_html=(
            "<p>Решила, что классический список проектов сверху вниз — скучно. "
            "Вместо этого сайт устроен как граф: узлы-кубики, которые связаны друг с другом, "
            "и по клику открывают разделы.</p>"
            "<p>Это первый пост в блоге. Дальше здесь будут заметки про разработку, "
            "разбор проектов и всё, что покажется интересным рассказать.</p>"
        ),
    )
    db.add(post)
    db.commit()


with next(get_db()) as db:  # type: ignore
    seed_data(db)


def reaction_counts_for(db: Session, post_id: str) -> dict:
    rows = db.query(models.Reaction.type).filter(models.Reaction.post_id == post_id).all()
    counts = Counter(r[0] for r in rows)
    return {t: counts.get(t, 0) for t in REACTION_TYPES}


@app.get("/posts", response_model=List[schemas.PostSummary])
def list_posts(db: Session = Depends(get_db)):
    return db.query(models.Post).order_by(models.Post.created_at.desc()).all()


@app.get("/posts/{post_id}", response_model=schemas.PostDetail)
def get_post(post_id: str, client_id: str | None = None, db: Session = Depends(get_db)):
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Пост не найден")

    # Каждый просмотр карточки поста увеличивает счётчик.
    post.views += 1
    db.commit()
    db.refresh(post)

    comments_out = []
    for c in post.comments:
        comment_data = schemas.CommentOut.model_validate(c)
        comment_data.is_mine = bool(client_id) and c.client_id == client_id
        comments_out.append(comment_data)

    return schemas.PostDetail(
        id=post.id,
        title=post.title,
        excerpt=post.excerpt,
        content_html=post.content_html,
        created_at=post.created_at,
        views=post.views,
        comments=comments_out,
        reaction_counts=reaction_counts_for(db, post_id),
    )


@app.get("/posts/{post_id}/comments", response_model=List[schemas.CommentOut])
def list_comments(post_id: str, db: Session = Depends(get_db)):
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Пост не найден")
    return db.query(models.Comment).filter(models.Comment.post_id == post_id).order_by(models.Comment.created_at).all()


@app.post("/posts/{post_id}/comments", response_model=schemas.CommentOut, status_code=201)
def add_comment(post_id: str, comment: schemas.CommentCreate, db: Session = Depends(get_db)):
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Пост не найден")
    db_comment = models.Comment(
        post_id=post_id, name=comment.name, text=comment.text, client_id=comment.client_id
    )
    db.add(db_comment)
    db.commit()
    db.refresh(db_comment)
    result = schemas.CommentOut.model_validate(db_comment)
    result.is_mine = True
    return result


@app.delete("/posts/{post_id}/comments/{comment_id}", status_code=204)
def delete_comment(post_id: str, comment_id: int, client_id: str, db: Session = Depends(get_db)):
    comment = db.query(models.Comment).filter(
        models.Comment.id == comment_id, models.Comment.post_id == post_id
    ).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Комментарий не найден")
    if comment.client_id != client_id:
        raise HTTPException(status_code=403, detail="Можно удалять только свои комментарии")
    db.delete(comment)
    db.commit()
    return None


@app.get("/posts/{post_id}/reactions", response_model=schemas.ReactionSummary)
def get_reactions(post_id: str, client_id: str, db: Session = Depends(get_db)):
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Пост не найден")
    mine = db.query(models.Reaction.type).filter(
        models.Reaction.post_id == post_id, models.Reaction.client_id == client_id
    ).all()
    return schemas.ReactionSummary(
        counts=reaction_counts_for(db, post_id),
        my_reactions=[m[0] for m in mine],
    )


@app.post("/posts/{post_id}/reactions", response_model=schemas.ReactionSummary)
def toggle_reaction(post_id: str, reaction: schemas.ReactionCreate, db: Session = Depends(get_db)):
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Пост не найден")

    existing = db.query(models.Reaction).filter(
        models.Reaction.post_id == post_id,
        models.Reaction.client_id == reaction.client_id,
        models.Reaction.type == reaction.type,
    ).first()

    if existing:
        db.delete(existing)  # повторный клик — снимаем реакцию
    else:
        db.add(models.Reaction(post_id=post_id, client_id=reaction.client_id, type=reaction.type))
    db.commit()

    mine = db.query(models.Reaction.type).filter(
        models.Reaction.post_id == post_id, models.Reaction.client_id == reaction.client_id
    ).all()
    return schemas.ReactionSummary(
        counts=reaction_counts_for(db, post_id),
        my_reactions=[m[0] for m in mine],
    )
