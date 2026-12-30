"""A database session for each request."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session


def get_db(request: Request) -> Iterator[Session]:
    """Commit when the handler returns, roll back when it raises."""
    session: Session = request.app.state.session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


#: The session ends with the handler, before the answer is sent. A browser asks again the moment it is answered,
#: and what it has just said must be stored by then; a commit that fails must also be able to say so. Left to
#: FastAPI's default, the commit would come after the answer had gone.
DbSession = Annotated[Session, Depends(get_db, scope="function")]
