"""The 1:1 profile row is created on first access. Two first reads racing used to
make the loser fail with a UniqueViolation (500); it must return the winner's row."""

from sqlmodel import Session, select

from app.api.routes.profile import _get_or_create_profile
from app.core.db import engine
from app.models import PatientProfile
from tests.utils.user import create_random_user


def test_second_first_read_returns_the_row_the_other_request_created(
    db: Session,
) -> None:
    user = create_random_user(db)

    # The other request commits its insert between our SELECT and our INSERT.
    with Session(engine) as other:
        winner = _get_or_create_profile(other, user)  # type: ignore[arg-type]
        winner_id = winner.id

    real_exec = db.exec
    calls = {"n": 0}

    def exec_missing_first(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        calls["n"] += 1
        result = real_exec(*args, **kwargs)
        if calls["n"] == 1:
            result.close()
            return real_exec(select(PatientProfile).where(PatientProfile.id == None))  # noqa: E711
        return result

    db.exec = exec_missing_first  # type: ignore[method-assign]
    try:
        profile = _get_or_create_profile(db, user)  # type: ignore[arg-type]
    finally:
        db.exec = real_exec  # type: ignore[method-assign]

    assert profile.id == winner_id
    rows = db.exec(
        select(PatientProfile).where(PatientProfile.user_id == user.id)
    ).all()
    assert len(rows) == 1
