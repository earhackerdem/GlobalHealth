"""Sharing the summary for a doctor (FR-012, FR-014, D26).

Contract: openspec/changes/mock-en-la-app/design.md, «Contrato de compartir».
All data here is fictitious.
"""

import json
import uuid
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session

from app.core.config import settings
from app.core.consent_text import CONSENT_TEXTS
from tests.utils.user import authentication_token_from_email
from tests.utils.utils import random_email

API = settings.API_V1_STR
Headers = dict[str, str]


def _new_user(client: TestClient, db: Session, *, consent: bool = True) -> Headers:
    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    if consent:
        r = client.post(
            f"{API}/consent", headers=headers, json={"version": max(CONSENT_TEXTS)}
        )
        assert r.status_code in (200, 201), r.text
    return headers


@pytest.fixture
def patient(client: TestClient, db: Session) -> Headers:
    return _new_user(client, db)


def _chronic(client: TestClient, headers: Headers, **fields: Any) -> str:
    r = client.post(
        f"{API}/profile/history", headers=headers, json={"section": "chronic", **fields}
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


def _prescription(
    client: TestClient, headers: Headers, *medicines: dict[str, Any], **fields: Any
) -> dict[str, Any]:
    r = client.post(
        f"{API}/health-records/",
        headers=headers,
        json={
            "record_type": "prescription",
            "occurred_on": date(2026, 3, 10).isoformat(),
            "medicines": list(medicines),
            **fields,
        },
    )
    assert r.status_code == 201, r.text
    body: dict[str, Any] = r.json()
    return body


SERTRALINE = {"name": "Sertralina", "dose": "50 mg", "sensitive": True}
LEVOTHYROXINE = {"name": "Levotiroxina", "dose": "75 mcg"}


def _share(client: TestClient, headers: Headers, *exclude: str) -> dict[str, Any]:
    r = client.post(
        f"{API}/summary/share",
        headers=headers,
        json={"format": "link", "exclude": list(exclude)},
    )
    assert r.status_code == 201, r.text
    body: dict[str, Any] = r.json()
    return body


def _token(share: dict[str, Any]) -> str:
    return str(share["url"]).split("#", 1)[1]


def _open(client: TestClient, share: dict[str, Any]) -> dict[str, Any]:
    r = client.post(f"{API}/shared/open", json={"token": _token(share)})
    assert r.status_code == 200, r.text
    assert r.headers["cache-control"] == "no-store"
    body: dict[str, Any] = r.json()
    return body


def test_shares_everything_by_default(client: TestClient, patient: Headers) -> None:
    _chronic(client, patient, condition="anxiety", treatment="Terapia")
    _prescription(client, patient, SERTRALINE, LEVOTHYROXINE)
    share = _share(client, patient)
    assert share["url"].startswith(f"{settings.FRONTEND_HOST}/compartido#")
    opened = _open(client, share)
    assert opened["not_shared"] == 0
    summary = opened["summary"]
    assert [(c["condition"], c["sensitive"]) for c in summary["chronic"]] == [
        ("anxiety", True)
    ]
    assert [(m["name"], m["sensitive"]) for m in summary["medicines"]] == [
        ("Sertralina", True),
        ("Levotiroxina", False),
    ]


def test_excluded_medicine_is_absent(client: TestClient, patient: Headers) -> None:
    record = _prescription(client, patient, SERTRALINE, LEVOTHYROXINE)
    opened = _open(client, _share(client, patient, record["medicines"][0]["id"]))
    assert opened["not_shared"] == 1
    assert [m["name"] for m in opened["summary"]["medicines"]] == ["Levotiroxina"]
    assert "sertralina" not in json.dumps(opened).lower()


def test_excluded_chronic_is_absent(client: TestClient, patient: Headers) -> None:
    anxiety = _chronic(
        client, patient, condition="anxiety", treatment="Terapia semanal"
    )
    _chronic(client, patient, condition="hypothyroidism")
    opened = _open(client, _share(client, patient, anxiety))
    assert opened["not_shared"] == 1
    assert [c["condition"] for c in opened["summary"]["chronic"]] == ["hypothyroidism"]
    assert "Terapia semanal" not in json.dumps(opened)


@pytest.mark.parametrize(
    "mention", ["sertralina", "SERTRALINA 50", "Sertralína en la noche"]
)
def test_free_text_naming_excluded_item_is_blanked(
    client: TestClient, patient: Headers, mention: str
) -> None:
    _chronic(client, patient, condition="hypothyroidism", treatment=mention)
    _chronic(client, patient, condition="asthma", treatment="Salbutamol")
    r = client.post(
        f"{API}/profile/family-history",
        headers=patient,
        json={
            "condition": "other",
            "other_text": "Migraña",
            "relatives": ["mother"],
            "note": f"También toma {mention}",
        },
    )
    assert r.status_code == 201, r.text
    record = _prescription(client, patient, SERTRALINE)
    summary = _open(client, _share(client, patient, record["medicines"][0]["id"]))[
        "summary"
    ]
    treatments = {c["condition"]: c["treatment"] for c in summary["chronic"]}
    assert treatments == {"hypothyroidism": None, "asthma": "Salbutamol"}
    assert summary["family"][0]["note"] is None


def test_allergies_are_never_filtered(client: TestClient, patient: Headers) -> None:
    r = client.put(
        f"{API}/profile", headers=patient, json={"allergies": "Sertralina (ronchas)"}
    )
    assert r.status_code == 200, r.text
    record = _prescription(client, patient, SERTRALINE)
    summary = _open(client, _share(client, patient, record["medicines"][0]["id"]))[
        "summary"
    ]
    assert summary["allergies"] == "Sertralina (ronchas)"


def test_editing_prescription_does_not_reveal_excluded(
    client: TestClient, patient: Headers
) -> None:
    record = _prescription(client, patient, SERTRALINE, LEVOTHYROXINE)
    share = _share(client, patient, record["medicines"][0]["id"])
    r = client.patch(
        f"{API}/health-records/{record['id']}",
        headers=patient,
        json={"medicines": [SERTRALINE, LEVOTHYROXINE]},
    )
    assert r.status_code == 200, r.text
    assert [m["name"] for m in _open(client, share)["summary"]["medicines"]] == [
        "Levotiroxina"
    ]


def test_later_data_is_not_shared(client: TestClient, patient: Headers) -> None:
    share = _share(client, patient)
    _chronic(client, patient, condition="depression")
    _prescription(client, patient, SERTRALINE)
    summary = _open(client, share)["summary"]
    assert summary["chronic"] == []
    assert summary["medicines"] == []


def test_only_what_the_screen_shows(client: TestClient, patient: Headers) -> None:
    _chronic(client, patient, condition="asthma", note="nota privada de la crónica")
    _prescription(
        client,
        patient,
        LEVOTHYROXINE,
        professional="Dra. Ficticia",
        notes="nota privada",
    )
    archived = _prescription(client, patient, {"name": "Naproxeno"})
    r = client.patch(
        f"{API}/health-records/{archived['id']}",
        headers=patient,
        json={"archived": True},
    )
    assert r.status_code == 200, r.text
    opened = _open(client, _share(client, patient))
    raw = json.dumps(opened, ensure_ascii=False)
    for hidden in ("nota privada", "Dra. Ficticia", "Naproxeno", "owner_id", "user_id"):
        assert hidden not in raw
    assert set(opened["summary"]) == {
        "birth_date", "sex", "allergies", "blood_type", "weight", "height",
        "sections_none", "family", "pathological", "chronic", "medicines",
    }  # fmt: skip


def test_rejects_exclusions_that_are_not_own_sensitive_items(
    client: TestClient, db: Session, patient: Headers
) -> None:
    not_sensitive = _chronic(client, patient, condition="asthma")
    record = _prescription(client, patient, LEVOTHYROXINE)
    archived = _prescription(client, patient, SERTRALINE)
    client.patch(
        f"{API}/health-records/{archived['id']}",
        headers=patient,
        json={"archived": True},
    )
    foreign = _chronic(client, _new_user(client, db), condition="anxiety")
    for bad in (
        not_sensitive,
        record["medicines"][0]["id"],
        archived["medicines"][0]["id"],
        foreign,
        str(uuid.uuid4()),
    ):
        r = client.post(
            f"{API}/summary/share",
            headers=patient,
            json={"format": "link", "exclude": [bad]},
        )
        assert r.status_code == 422, bad
    assert client.get(f"{API}/summary/shares", headers=patient).json()["count"] == 0


def test_requires_session(client: TestClient) -> None:
    r = client.post(f"{API}/summary/share", json={"format": "link", "exclude": []})
    assert r.status_code == 401


def test_requires_consent(client: TestClient, db: Session) -> None:
    r = client.post(
        f"{API}/summary/share",
        headers=_new_user(client, db, consent=False),
        json={"format": "link", "exclude": []},
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "CONSENT_REQUIRED"


def test_pdf_is_not_available_yet(client: TestClient, patient: Headers) -> None:
    r = client.post(
        f"{API}/summary/share", headers=patient, json={"format": "pdf", "exclude": []}
    )
    assert r.status_code == 422
    assert r.json()["detail"] == "El PDF todavía no está disponible"


def test_nothing_readable_at_rest(
    client: TestClient, db: Session, patient: Headers
) -> None:
    _prescription(client, patient, LEVOTHYROXINE)
    share = _share(client, patient)
    row = db.execute(
        text("SELECT * FROM share_link WHERE id = :id"), {"id": share["id"]}
    ).one()
    stored = " ".join(str(value) for value in row)
    assert _token(share) not in stored
    assert "Levotiroxina" not in stored


def test_every_open_is_logged(
    client: TestClient, db: Session, patient: Headers
) -> None:
    share = _share(client, patient)
    for _ in range(3):
        _open(client, share)
    count = db.execute(
        text("SELECT count(*) FROM share_link_access WHERE link_id = :id"),
        {"id": share["id"]},
    ).scalar_one()
    assert count == 3


def test_revoked_link_stops_opening(client: TestClient, patient: Headers) -> None:
    share = _share(client, patient)
    _open(client, share)
    r = client.delete(f"{API}/summary/shares/{share['id']}", headers=patient)
    assert r.status_code == 200, r.text
    revoked = client.post(f"{API}/shared/open", json={"token": _token(share)})
    unknown = client.post(f"{API}/shared/open", json={"token": "no-existe"})
    assert revoked.status_code == unknown.status_code == 404
    assert revoked.json() == unknown.json()


def test_only_owner_lists_and_revokes(
    client: TestClient, db: Session, patient: Headers
) -> None:
    share = _share(client, patient)
    other = _new_user(client, db)
    assert client.get(f"{API}/summary/shares", headers=other).json()["count"] == 0
    r = client.delete(f"{API}/summary/shares/{share['id']}", headers=other)
    assert r.status_code == 404
    _open(client, share)
    mine = client.get(f"{API}/summary/shares", headers=patient).json()
    assert [s["id"] for s in mine["data"]] == [share["id"]]
    assert "url" not in mine["data"][0]


def test_medicine_sensitive_flag_round_trip(
    client: TestClient, db: Session, patient: Headers
) -> None:
    record = _prescription(client, patient, SERTRALINE, LEVOTHYROXINE)
    r = client.get(f"{API}/health-records/{record['id']}", headers=patient)
    assert [m["sensitive"] for m in r.json()["medicines"]] == [True, False]
    stored = db.execute(
        text("SELECT sensitive FROM health_record_medicine WHERE id = :id"),
        {"id": record["medicines"][0]["id"]},
    ).scalar_one()
    assert isinstance(stored, str)
    assert stored.lower() not in ("true", "1", "t")


def test_excluding_a_medicine_hides_it_from_every_prescription(
    client: TestClient, patient: Headers
) -> None:
    first = _prescription(client, patient, SERTRALINE)
    _prescription(
        client, patient, {"name": "sertralina", "dose": "100 mg"}, LEVOTHYROXINE
    )
    opened = _open(client, _share(client, patient, first["medicines"][0]["id"]))
    assert [m["name"] for m in opened["summary"]["medicines"]] == ["Levotiroxina"]
    assert opened["not_shared"] == 1


@pytest.mark.parametrize(
    ("age", "status"), [("23 hours 59 minutes", 200), ("24 hours 1 minute", 404)]
)
def test_link_expires_after_24_hours(
    client: TestClient, db: Session, patient: Headers, age: str, status: int
) -> None:
    """The screen offers «Enlace que vence en 24 h»."""
    share = _share(client, patient)
    db.execute(
        text(
            "UPDATE share_link SET created_at = (now() AT TIME ZONE 'UTC') - CAST(:age AS interval) "
            "WHERE id = :id"
        ),
        {"age": age, "id": share["id"]},
    )
    db.commit()
    r = client.post(f"{API}/shared/open", json={"token": _token(share)})
    assert r.status_code == status
    if status == 404:
        unknown = client.post(f"{API}/shared/open", json={"token": "no-existe"})
        assert r.json() == unknown.json()


def test_shared_summary_names_the_patient_as_of_sharing(
    client: TestClient, patient: Headers
) -> None:
    def rename(name: str) -> None:
        r = client.patch(f"{API}/users/me", headers=patient, json={"full_name": name})
        assert r.status_code == 200, r.text

    rename("Mariana Ficticia")
    share = _share(client, patient)
    rename("Otro Nombre")
    assert _open(client, share)["patient_name"] == "Mariana Ficticia"


def test_patient_without_a_name_shares_none(
    client: TestClient, patient: Headers
) -> None:
    assert _open(client, _share(client, patient))["patient_name"] is None
