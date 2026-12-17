"""Debt of the PR #53 review, closed: what the patient confirms is bound to the
texts they saw, a repeated condition is not shared as a clue, creating a link
and deleting data are serialized, and dead links keep no snapshot.
All data here is fictitious."""

import threading
import time
import uuid
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session

from app import crud
from app.models import HealthRecord, ShareLink
from tests.api.routes.test_summary_share import (
    API,
    LEVOTHYROXINE,
    Headers,
    _chronic,
    _entry,
    _exclude_sertraline,
    _prescription,
    _share,
    _share_response,
    _token,
    patient,  # noqa: F401  (fixture)
)

ALLERGY = "Sertralina: síndrome serotoninérgico"
LATER = "Ajuste por sertralina"


def _post(
    client: TestClient, headers: Headers, exclude: list[str], acknowledged: list[str]
) -> Any:
    return client.post(
        f"{API}/summary/share",
        headers=headers,
        json={"format": "link", "exclude": exclude, "acknowledged_texts": acknowledged},
    )


# --- (b) the confirmation is bound to the texts that were shown ----------------


def test_confirming_one_text_does_not_cover_another(
    client: TestClient,
    patient: Headers,  # noqa: F811
) -> None:
    excluded = _exclude_sertraline(client, patient)
    client.put(f"{API}/profile", headers=patient, json={"allergies": ALLERGY})
    r = _share_response(client, patient, excluded)
    assert r.status_code == 409 and r.json()["detail"]["texts"] == [ALLERGY]

    # Something else naming it appears before the patient confirms (another tab).
    _entry(client, patient, "past", condition="other", other_text=LATER)

    r = _post(client, patient, [excluded], [ALLERGY])
    assert r.status_code == 409, r.text
    assert r.json()["detail"]["texts"] == [LATER]

    r = _post(client, patient, [excluded], [ALLERGY, LATER])
    assert r.status_code == 201, r.text


def test_the_bare_flag_no_longer_skips_the_warning(
    client: TestClient,
    patient: Headers,  # noqa: F811
) -> None:
    excluded = _exclude_sertraline(client, patient)
    client.put(f"{API}/profile", headers=patient, json={"allergies": ALLERGY})
    r = client.post(
        f"{API}/summary/share",
        headers=patient,
        json={"format": "link", "exclude": [excluded], "acknowledge_mentions": True},
    )
    assert r.status_code == 409, r.text


# --- (a) a repeated catalog condition is not shared as a clue ------------------


def test_same_condition_left_out_and_shared_asks_first(
    client: TestClient,
    patient: Headers,  # noqa: F811
) -> None:
    sensitive = _chronic(client, patient, condition="depression", sensitive=True)
    _chronic(client, patient, condition="depression")
    r = _share_response(client, patient, sensitive)
    assert r.status_code == 409, r.text
    assert r.json()["detail"]["texts"] == ["Depresión"]
    assert _post(client, patient, [sensitive], ["Depresión"]).status_code == 201


def test_a_different_condition_does_not_ask(
    client: TestClient,
    patient: Headers,  # noqa: F811
) -> None:
    sensitive = _chronic(client, patient, condition="depression", sensitive=True)
    _chronic(client, patient, condition="asthma")
    assert _share_response(client, patient, sensitive).status_code == 201


# --- (c) creating a link and deleting data do not interleave -------------------


def test_creating_a_link_waits_for_a_delete_in_flight(
    client: TestClient,
    db: Session,
    patient: Headers,  # noqa: F811
) -> None:
    record = _prescription(client, patient, LEVOTHYROXINE)
    me = client.get(f"{API}/users/me", headers=patient).json()["id"]

    # An in-flight delete: it holds the owner's lock, data gone, links to revoke.
    crud.lock_share_links(session=db, owner_id=uuid.UUID(me))
    outcome: dict[str, Any] = {}

    def create() -> None:
        outcome["response"] = _share_response(client, patient)

    thread = threading.Thread(target=create)
    thread.start()
    time.sleep(0.6)
    assert thread.is_alive(), "the link was created while a delete was in flight"

    db.delete(db.get_one(HealthRecord, uuid.UUID(record["id"])))
    crud.revoke_share_links(session=db, owner_id=uuid.UUID(me))
    db.commit()
    thread.join(timeout=10)

    assert outcome["response"].status_code == 201, outcome["response"].text
    opened = client.post(
        f"{API}/shared/open", json={"token": _token(outcome["response"].json())}
    )
    assert opened.status_code == 200
    assert opened.json()["summary"]["medicines"] == []


# --- (d) dead links keep no snapshot -------------------------------------------


def _snapshot(db: Session, link_id: str) -> str | None:
    db.expire_all()
    return db.get_one(ShareLink, uuid.UUID(link_id)).snapshot


def _age(db: Session, link_id: str, interval: str) -> None:
    db.execute(
        text(
            "UPDATE share_link SET created_at = (now() AT TIME ZONE 'UTC') "
            "- CAST(:age AS interval) WHERE id = :id"
        ),
        {"age": interval, "id": link_id},
    )
    db.commit()


def test_revoking_a_link_erases_its_snapshot(
    client: TestClient,
    db: Session,
    patient: Headers,  # noqa: F811
) -> None:
    _prescription(client, patient, LEVOTHYROXINE)
    share = _share(client, patient)
    assert "Levotiroxina" in (_snapshot(db, share["id"]) or "")
    client.delete(f"{API}/summary/shares/{share['id']}", headers=patient)
    assert _snapshot(db, share["id"]) is None


def test_deleting_data_erases_the_snapshots_it_turns_off(
    client: TestClient,
    db: Session,
    patient: Headers,  # noqa: F811
) -> None:
    record = _prescription(client, patient, LEVOTHYROXINE)
    share = _share(client, patient)
    client.delete(f"{API}/health-records/{record['id']}", headers=patient)
    assert _snapshot(db, share["id"]) is None


def test_an_expired_link_is_erased_when_it_is_found(
    client: TestClient,
    db: Session,
    patient: Headers,  # noqa: F811
) -> None:
    _prescription(client, patient, LEVOTHYROXINE)
    share = _share(client, patient)
    _age(db, share["id"], "25 hours")
    r = client.post(f"{API}/shared/open", json={"token": _token(share)})
    assert r.status_code == 404
    assert _snapshot(db, share["id"]) is None


def test_an_expired_link_is_erased_when_anyone_creates_another(
    client: TestClient,
    db: Session,
    patient: Headers,  # noqa: F811
) -> None:
    _prescription(client, patient, LEVOTHYROXINE)
    old = _share(client, patient)
    _age(db, old["id"], "25 hours")
    _share(client, patient)
    assert _snapshot(db, old["id"]) is None


def test_a_live_link_keeps_its_snapshot(
    client: TestClient,
    db: Session,
    patient: Headers,  # noqa: F811
) -> None:
    _prescription(client, patient, LEVOTHYROXINE)
    live = _share(client, patient)
    _share(client, patient)
    assert "Levotiroxina" in (_snapshot(db, live["id"]) or "")
