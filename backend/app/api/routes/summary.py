"""Sharing the summary for a doctor (FR-012, FR-014, D26).

Contract in openspec/changes/mock-en-la-app/design.md, «Contrato de compartir».
A link stores an encrypted snapshot, filtered when it is created: it is never
recomputed, so editing the expediente later cannot reveal what was left out.
"""

import hashlib
import secrets
import unicodedata
import uuid
from collections.abc import Iterable
from datetime import UTC, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException, Response
from sqlmodel import col, select

from app.api.deps import ConsentedUser, SessionDep
from app.api.routes.profile import (
    _family_history_public,
    _get_or_create_profile,
    _owned_history,
    _profile_public,
)
from app.core.config import settings
from app.models import (
    ChronicHistoryEntry,
    FamilyHistory,
    HealthRecord,
    HealthRecordMedicine,
    Message,
    ShareCreate,
    ShareCreated,
    SharedOpen,
    SharedSummaryPublic,
    ShareLink,
    ShareLinkAccess,
    ShareLinkPublic,
    ShareLinksPublic,
    StoredShare,
    SummaryChronicEntry,
    SummaryFamilyEntry,
    SummaryMedicineEntry,
    SummaryPathologicalEntry,
    SummarySnapshot,
    get_datetime_utc,
)

router = APIRouter(prefix="/summary", tags=["summary"])
public_router = APIRouter(prefix="/shared", tags=["shared"])

# What the screen promises the patient: «Enlace que vence en 24 h».
LINK_LIFETIME = timedelta(hours=24)


def _fold(value: str) -> str:
    """Lowercase without accents, to compare names as a person would."""
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c)).strip()


def _without_mentions(value: str | None, hidden: Iterable[str]) -> str | None:
    """Free text that names something left out is dropped whole."""
    if value is None:
        return None
    folded = _fold(value)
    return None if any(term in folded for term in hidden) else value


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _active_medicines(
    session: SessionDep, current_user: ConsentedUser
) -> list[tuple[HealthRecord, HealthRecordMedicine]]:
    records = session.exec(
        select(HealthRecord)
        .where(
            HealthRecord.owner_id == current_user.id,
            HealthRecord.record_type == "prescription",
            col(HealthRecord.archived).is_(False),
        )
        .order_by(col(HealthRecord.occurred_on).desc())
    ).all()
    return [(record, m) for record in records for m in record.medicines]


def _build_share(
    session: SessionDep, current_user: ConsentedUser, exclude: set[uuid.UUID]
) -> StoredShare:
    history = _owned_history(session, current_user)
    chronic = [e for e in history if isinstance(e, ChronicHistoryEntry)]
    medicines = _active_medicines(session, current_user)

    excluded_chronic = [e for e in chronic if e.sensitive and e.id in exclude]
    excluded_medicines = [m for _, m in medicines if m.sensitive and m.id in exclude]
    found = {e.id for e in excluded_chronic} | {m.id for m in excluded_medicines}
    if found != exclude:
        raise HTTPException(
            status_code=422,
            detail="Solo puedes dejar fuera datos tuyos marcados como sensibles",
        )

    # A medicine is left out by name: the same one in another prescription goes too.
    medicine_names = {_fold(m.name) for m in excluded_medicines}
    hidden = medicine_names | {
        _fold(e.other_text) for e in excluded_chronic if e.other_text
    }
    hidden.discard("")

    profile = _profile_public(
        session, current_user, _get_or_create_profile(session, current_user)
    )
    family = session.exec(
        select(FamilyHistory)
        .where(FamilyHistory.user_id == current_user.id)
        .order_by(col(FamilyHistory.created_at).asc())
    ).all()

    pathological = []
    for entry in history:
        if isinstance(entry, ChronicHistoryEntry):
            continue
        fields = entry.model_dump(
            include=set(SummaryPathologicalEntry.model_fields), exclude_none=True
        )
        if "reason" in fields:
            fields["reason"] = _without_mentions(fields["reason"], hidden)
        pathological.append(SummaryPathologicalEntry.model_validate(fields))

    summary = SummarySnapshot(
        birth_date=profile.birth_date,
        sex=profile.sex,
        # Never filtered: an allergy left out of a summary can hurt the patient.
        allergies=profile.allergies,
        blood_type=profile.blood_type,
        weight=profile.latest_weight.value if profile.latest_weight else None,
        height=profile.latest_height.value if profile.latest_height else None,
        sections_none=profile.sections_none,
        family=[
            SummaryFamilyEntry(
                condition=row.condition,
                other_text=row.other_text,
                relatives=row.relatives,
                note=_without_mentions(row.note, hidden),
            )
            for row in map(_family_history_public, family)
        ],
        pathological=pathological,
        chronic=[
            SummaryChronicEntry(
                condition=e.condition,
                other_text=e.other_text,
                sensitive=bool(e.sensitive),
                status=e.status,
                since=e.since,
                treatment=_without_mentions(e.treatment, hidden),
            )
            for e in chronic
            if e not in excluded_chronic
        ],
        medicines=[
            SummaryMedicineEntry(
                name=m.name,
                dose=m.dose,
                frequency=m.frequency,
                prescribed_on=record.occurred_on,
                sensitive=m.sensitive,
            )
            for record, m in medicines
            if _fold(m.name) not in medicine_names
        ],
    )
    not_shared = len(excluded_chronic) + len(medicine_names)
    return StoredShare(
        patient_name=current_user.full_name or None,
        not_shared=not_shared,
        summary=summary,
    )


@router.post("/share", response_model=ShareCreated, status_code=201)
def create_share(
    *, session: SessionDep, current_user: ConsentedUser, share_in: ShareCreate
) -> Any:
    """Create a link to the summary as it is now, minus ``exclude``. The token
    travels in the URL fragment, which browsers do not send to the server."""
    if share_in.format == "pdf":
        raise HTTPException(status_code=422, detail="El PDF todavía no está disponible")
    stored = _build_share(session, current_user, set(share_in.exclude))
    token = secrets.token_urlsafe(32)
    link = ShareLink(
        user_id=current_user.id,
        token_hash=_token_hash(token),
        snapshot=stored.model_dump_json(),
    )
    session.add(link)
    session.commit()
    session.refresh(link)
    base = settings.FRONTEND_HOST.rstrip("/")
    return ShareCreated(id=link.id, url=f"{base}/compartido#{token}")


@router.get("/shares", response_model=ShareLinksPublic)
def read_shares(session: SessionDep, current_user: ConsentedUser) -> Any:
    """The session user's links, newest first. The URL is not recoverable."""
    links = session.exec(
        select(ShareLink)
        .where(ShareLink.user_id == current_user.id)
        .order_by(col(ShareLink.created_at).desc())
    ).all()
    data = [
        ShareLinkPublic.model_validate(link, from_attributes=True) for link in links
    ]
    return ShareLinksPublic(data=data, count=len(data))


@router.delete("/shares/{id}")
def revoke_share(
    session: SessionDep, current_user: ConsentedUser, id: uuid.UUID
) -> Message:
    """Turn a link off (FR-012). The row stays, with its access log."""
    link = session.get(ShareLink, id)
    if not link or link.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Enlace no encontrado")
    if link.revoked_at is None:
        link.revoked_at = get_datetime_utc()
        session.add(link)
        session.commit()
    return Message(message="Enlace desactivado")


@public_router.post("/open", response_model=SharedSummaryPublic)
def open_share(*, session: SessionDep, response: Response, open_in: SharedOpen) -> Any:
    """Open a link without an account. Unknown and revoked get the same 404;
    every successful open leaves a row in the access log (NFR-003)."""
    link = session.exec(
        select(ShareLink).where(
            ShareLink.token_hash == _token_hash(open_in.token),
            col(ShareLink.revoked_at).is_(None),
        )
    ).first()
    # The column has no time zone and holds UTC.
    if (
        link is None
        or get_datetime_utc() - link.created_at.replace(tzinfo=UTC) > LINK_LIFETIME
    ):
        raise HTTPException(status_code=404, detail="Este enlace no está disponible")
    stored = StoredShare.model_validate_json(link.snapshot)
    session.add(ShareLinkAccess(link_id=link.id, resource="summary"))
    session.commit()
    session.refresh(link)
    response.headers["Cache-Control"] = "no-store"
    return SharedSummaryPublic(
        created_at=link.created_at,
        patient_name=stored.patient_name,
        not_shared=stored.not_shared,
        summary=stored.summary,
    )
