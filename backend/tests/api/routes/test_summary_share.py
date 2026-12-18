"""Sharing the summary for a doctor (FR-012, FR-014, D26).

Contract: openspec/changes/archive/2026-12-17-mock-en-la-app/design.md, «Contrato de compartir».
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
    # It names what was left out: the patient confirms, and it goes unmodified.
    r = client.post(
        f"{API}/summary/share",
        headers=patient,
        json={
            "format": "link",
            "exclude": [record["medicines"][0]["id"]],
            "acknowledged_texts": ["Sertralina (ronchas)"],
        },
    )
    assert r.status_code == 201, r.text
    assert _open(client, r.json())["summary"]["allergies"] == "Sertralina (ronchas)"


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


# --- Review of PR #53: safety data, mentions, warning, revocation ------------


def _entry(client: TestClient, headers: Headers, section: str, **fields: Any) -> str:
    r = client.post(
        f"{API}/profile/history", headers=headers, json={"section": section, **fields}
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


def _family(client: TestClient, headers: Headers, **fields: Any) -> str:
    r = client.post(
        f"{API}/profile/family-history",
        headers=headers,
        json={"relatives": ["mother"], **fields},
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


def _exclude_sertraline(client: TestClient, headers: Headers) -> str:
    return str(_prescription(client, headers, SERTRALINE)["medicines"][0]["id"])


def test_safety_data_is_shared(client: TestClient, patient: Headers) -> None:
    _entry(
        client,
        patient,
        "surgeries",
        kind="surgery",
        name="Colecistectomía",
        reason="Cálculos en la vesícula",
        complications="Sangrado",
        anesthesia_reaction="yes",
        anesthesia_reaction_detail="Broncoespasmo",
        implant="Clips de titanio",
    )
    _entry(
        client,
        patient,
        "fractures",
        what="Fémur",
        implant="Clavo intramedular",
        sequelae="Cojera leve",
    )
    _entry(client, patient, "transfusions", reaction="yes", reaction_detail="Urticaria")
    pathological = {
        e["section"]: e
        for e in _open(client, _share(client, patient))["summary"]["pathological"]
    }
    surgery = pathological["surgeries"]
    assert surgery["reason"] == "Cálculos en la vesícula"
    assert surgery["complications"] == "Sangrado"
    assert surgery["anesthesia_reaction"] == "yes"
    assert surgery["anesthesia_reaction_detail"] == "Broncoespasmo"
    assert surgery["implant"] == "Clips de titanio"
    assert pathological["fractures"]["implant"] == "Clavo intramedular"
    assert pathological["fractures"]["sequelae"] == "Cojera leve"
    assert pathological["transfusions"]["reaction"] == "yes"
    assert pathological["transfusions"]["reaction_detail"] == "Urticaria"


def test_sequelae_of_a_past_illness_stay_out(
    client: TestClient, patient: Headers
) -> None:
    """The summary shows the sequelae of a fracture only."""
    _entry(client, patient, "past", condition="dengue", sequelae="secuela privada")
    assert "secuela privada" not in json.dumps(_open(client, _share(client, patient)))


@pytest.mark.parametrize(
    ("condition", "mention"),
    [
        ("depression", "Internamiento por depresión"),
        ("depression", "cuadro depresivo"),
        ("anxiety", "Crisis de ANSIEDAD"),
        ("bipolar_disorder", "control de bipolaridad"),
        ("bipolar_disorder", "episodio bipolar"),
        ("bipolar_disorder", "Trastorno bipolar"),
        ("substance_use", "desintoxicación por alcoholismo"),
        ("substance_use", "Consumo de alcohol u otras sustancias"),
        ("epilepsy", "crisis por epilepsia"),
    ],
)
def test_excluded_catalog_condition_hides_its_name(
    client: TestClient, patient: Headers, condition: str, mention: str
) -> None:
    excluded = _chronic(client, patient, condition=condition, sensitive=True)
    _chronic(client, patient, condition="asthma", treatment=mention)
    _entry(client, patient, "surgeries", name="Hospitalización", reason=mention)
    _family(client, patient, condition="other", other_text="Migraña", note=mention)
    summary = _open(client, _share(client, patient, excluded))["summary"]
    assert [c["treatment"] for c in summary["chronic"]] == [None]
    assert summary["pathological"][0]["reason"] is None
    assert summary["family"][0]["note"] is None


@pytest.mark.parametrize(
    "other_name",
    [
        "Sertralina 100 mg",
        "Sertralina (Altruline)",
        "SERTRALÍNA genérica",
        "sertralina100",
    ],
)
def test_excluding_a_medicine_hides_longer_names_of_it(
    client: TestClient, patient: Headers, other_name: str
) -> None:
    excluded = _exclude_sertraline(client, patient)
    _prescription(client, patient, {"name": other_name}, LEVOTHYROXINE)
    opened = _open(client, _share(client, patient, excluded))
    assert [m["name"] for m in opened["summary"]["medicines"]] == ["Levotiroxina"]
    assert opened["not_shared"] == 1


def test_a_name_inside_another_word_is_another_medicine(
    client: TestClient, patient: Headers
) -> None:
    record = _prescription(
        client,
        patient,
        {"name": "Litio", "sensitive": True},
        {"name": "Carbolitio"},
    )
    opened = _open(client, _share(client, patient, record["medicines"][0]["id"]))
    assert [m["name"] for m in opened["summary"]["medicines"]] == ["Carbolitio"]


@pytest.mark.parametrize(
    ("treatment", "kept"),
    [
        ("Inhalador según protocolo", True),
        ("Autocuidado", True),
        ("Terapia para el TOC.", False),
        ("(toc) en remisión", False),
    ],
)
def test_mentions_match_whole_words(
    client: TestClient, patient: Headers, treatment: str, kept: bool
) -> None:
    excluded = _chronic(
        client, patient, condition="other", other_text="TOC", sensitive=True
    )
    _chronic(client, patient, condition="asthma", treatment=treatment)
    summary = _open(client, _share(client, patient, excluded))["summary"]
    assert summary["chronic"][0]["treatment"] == (treatment if kept else None)


NAMED = "Ajuste por sertralina"


def _history_with(section: str, **fields: Any) -> Any:
    def create(client: TestClient, headers: Headers) -> None:
        _entry(client, headers, section, **fields)

    return create


def _family_with(client: TestClient, headers: Headers) -> None:
    _family(client, headers, condition="other", other_text=NAMED)


def _medicine_with(field: str) -> Any:
    def create(client: TestClient, headers: Headers) -> None:
        _prescription(client, headers, {"name": "Levotiroxina", field: NAMED})

    return create


SHOWN_FIELDS = [
    pytest.param(_history_with("surgeries", name=NAMED), id="surgery-name"),
    pytest.param(
        _history_with("surgeries", name="Apendicectomía", complications=NAMED),
        id="surgery-complications",
    ),
    pytest.param(
        _history_with(
            "surgeries",
            name="Apendicectomía",
            anesthesia_reaction="yes",
            anesthesia_reaction_detail=NAMED,
        ),
        id="anesthesia-detail",
    ),
    pytest.param(
        _history_with("surgeries", name="Apendicectomía", implant=NAMED),
        id="surgery-implant",
    ),
    pytest.param(_history_with("fractures", what=NAMED), id="fracture-what"),
    pytest.param(
        _history_with("fractures", what="Fémur", implant=NAMED), id="fracture-implant"
    ),
    pytest.param(
        _history_with("fractures", what="Fémur", sequelae=NAMED),
        id="fracture-sequelae",
    ),
    pytest.param(
        _history_with("transfusions", reaction="yes", reaction_detail=NAMED),
        id="transfusion-reaction",
    ),
    pytest.param(
        _history_with("past", condition="other", other_text=NAMED), id="past-other"
    ),
    pytest.param(
        _history_with("chronic", condition="other", other_text=NAMED),
        id="chronic-other",
    ),
    pytest.param(_family_with, id="family-other"),
    pytest.param(_medicine_with("dose"), id="medicine-dose"),
    pytest.param(_medicine_with("frequency"), id="medicine-frequency"),
]


@pytest.mark.parametrize("create", SHOWN_FIELDS)
def test_left_out_name_in_a_shown_field_warns_and_creates_nothing(
    client: TestClient, patient: Headers, create: Any
) -> None:
    excluded = _exclude_sertraline(client, patient)
    create(client, patient)
    body = {"format": "link", "exclude": [excluded]}
    r = client.post(f"{API}/summary/share", headers=patient, json=body)
    assert r.status_code == 409, r.text
    assert r.json()["detail"] == {
        "code": "excluded_name_in_shared_text",
        "texts": [NAMED],
    }
    assert client.get(f"{API}/summary/shares", headers=patient).json()["count"] == 0

    r = client.post(
        f"{API}/summary/share",
        headers=patient,
        json={**body, "acknowledged_texts": [NAMED]},
    )
    assert r.status_code == 201, r.text
    opened = _open(client, r.json())
    assert NAMED in json.dumps(opened["summary"])


@pytest.mark.parametrize("create", SHOWN_FIELDS)
def test_no_warning_when_nothing_is_left_out(
    client: TestClient, patient: Headers, create: Any
) -> None:
    _exclude_sertraline(client, patient)
    create(client, patient)
    _share(client, patient)


def test_blanked_narrative_does_not_warn(client: TestClient, patient: Headers) -> None:
    excluded = _exclude_sertraline(client, patient)
    _chronic(client, patient, condition="asthma", treatment=NAMED)
    _entry(client, patient, "transfusions", reason=NAMED)
    summary = _open(client, _share(client, patient, excluded))["summary"]
    assert "sertralina" not in json.dumps(summary).lower()


def test_patch_without_the_flag_keeps_a_medicine_sensitive(
    client: TestClient, patient: Headers
) -> None:
    record = _prescription(client, patient, SERTRALINE, LEVOTHYROXINE)
    r = client.patch(
        f"{API}/health-records/{record['id']}",
        headers=patient,
        json={
            "medicines": [
                {"name": "SERTRALÍNA", "dose": "100 mg", "frequency": None},
                {"name": "Levotiroxina", "dose": "75 mcg"},
                {"name": "Paracetamol"},
            ]
        },
    )
    assert r.status_code == 200, r.text
    assert [m["sensitive"] for m in r.json()["medicines"]] == [True, False, False]


def test_patch_with_the_flag_wins(client: TestClient, patient: Headers) -> None:
    record = _prescription(client, patient, SERTRALINE, LEVOTHYROXINE)
    r = client.patch(
        f"{API}/health-records/{record['id']}",
        headers=patient,
        json={
            "medicines": [
                {"name": "Sertralina", "sensitive": False},
                {"name": "Levotiroxina", "sensitive": True},
            ]
        },
    )
    assert r.status_code == 200, r.text
    assert [m["sensitive"] for m in r.json()["medicines"]] == [False, True]


def _delete_record(client: TestClient, headers: Headers) -> None:
    record = _prescription(client, headers, LEVOTHYROXINE)
    share = _share(client, headers)
    r = client.delete(f"{API}/health-records/{record['id']}", headers=headers)
    assert r.status_code == 200, r.text
    _assert_off(client, share)


def _delete_diagnosis(client: TestClient, headers: Headers) -> None:
    r = client.post(
        f"{API}/health-records/",
        headers=headers,
        json={
            "record_type": "diagnosis",
            "title": "Gastritis",
            "occurred_on": "2026-03-10",
        },
    )
    assert r.status_code == 201, r.text
    share = _share(client, headers)
    d = client.delete(f"{API}/health-records/{r.json()['id']}", headers=headers)
    assert d.status_code == 200, d.text
    _assert_off(client, share)


def _delete_history_entry(client: TestClient, headers: Headers) -> None:
    entry = _chronic(client, headers, condition="asthma")
    share = _share(client, headers)
    r = client.delete(f"{API}/profile/history/{entry}", headers=headers)
    assert r.status_code == 200, r.text
    _assert_off(client, share)


def _delete_family_entry(client: TestClient, headers: Headers) -> None:
    entry = _family(client, headers, condition="diabetes")
    share = _share(client, headers)
    r = client.delete(f"{API}/profile/family-history/{entry}", headers=headers)
    assert r.status_code == 200, r.text
    _assert_off(client, share)


def _patch_removing_a_medicine(client: TestClient, headers: Headers) -> None:
    record = _prescription(client, headers, SERTRALINE, LEVOTHYROXINE)
    share = _share(client, headers)
    r = client.patch(
        f"{API}/health-records/{record['id']}",
        headers=headers,
        json={"medicines": [LEVOTHYROXINE]},
    )
    assert r.status_code == 200, r.text
    _assert_off(client, share)


def _assert_off(client: TestClient, share: dict[str, Any]) -> None:
    r = client.post(f"{API}/shared/open", json={"token": _token(share)})
    assert r.status_code == 404


@pytest.mark.parametrize(
    "scenario",
    [
        _delete_record,
        _delete_diagnosis,
        _delete_history_entry,
        _delete_family_entry,
        _patch_removing_a_medicine,
    ],
)
def test_deleting_shared_data_turns_off_active_links(
    client: TestClient, db: Session, patient: Headers, scenario: Any
) -> None:
    other = _new_user(client, db)
    foreign = _share(client, other)
    earlier = _share(client, patient)
    scenario(client, patient)
    _assert_off(client, earlier)
    links = client.get(f"{API}/summary/shares", headers=patient).json()["data"]
    assert all(link["revoked_at"] for link in links)
    _open(client, foreign)


@pytest.mark.parametrize(
    "change",
    [
        {"notes": "otra nota"},
        {"medicines": [SERTRALINE, {"name": "Levotiroxina", "dose": "100 mcg"}]},
        {"medicines": [SERTRALINE, LEVOTHYROXINE, {"name": "Paracetamol"}]},
    ],
)
def test_editing_without_removing_keeps_links(
    client: TestClient, patient: Headers, change: dict[str, Any]
) -> None:
    record = _prescription(client, patient, SERTRALINE, LEVOTHYROXINE)
    share = _share(client, patient)
    r = client.patch(
        f"{API}/health-records/{record['id']}", headers=patient, json=change
    )
    assert r.status_code == 200, r.text
    _open(client, share)


def test_archiving_a_prescription_turns_off_active_links(
    client: TestClient, patient: Headers
) -> None:
    record = _prescription(client, patient, SERTRALINE, LEVOTHYROXINE)
    share = _share(client, patient)
    r = client.patch(
        f"{API}/health-records/{record['id']}", headers=patient, json={"archived": True}
    )
    assert r.status_code == 200, r.text
    _assert_off(client, share)


def test_unarchiving_a_prescription_keeps_links(
    client: TestClient, patient: Headers
) -> None:
    record = _prescription(client, patient, LEVOTHYROXINE)
    url = f"{API}/health-records/{record['id']}"
    r = client.patch(url, headers=patient, json={"archived": True})
    assert r.status_code == 200, r.text
    share = _share(client, patient)
    r = client.patch(url, headers=patient, json={"archived": False})
    assert r.status_code == 200, r.text
    _open(client, share)


def test_archiving_what_is_not_a_prescription_keeps_links(
    client: TestClient, patient: Headers
) -> None:
    r = client.post(
        f"{API}/health-records/",
        headers=patient,
        json={
            "record_type": "diagnosis",
            "occurred_on": "2026-03-10",
            "title": "Faringitis",
        },
    )
    assert r.status_code == 201, r.text
    share = _share(client, patient)
    r = client.patch(
        f"{API}/health-records/{r.json()['id']}",
        headers=patient,
        json={"archived": True},
    )
    assert r.status_code == 200, r.text
    _open(client, share)


def test_owner_revokes_without_current_consent(
    client: TestClient, db: Session, patient: Headers
) -> None:
    share = _share(client, patient)
    db.execute(
        text(
            "UPDATE consent_grant SET version = 'superseded' WHERE user_id = "
            "(SELECT user_id FROM share_link WHERE id = :id)"
        ),
        {"id": share["id"]},
    )
    db.commit()
    assert client.get(f"{API}/summary/shares", headers=patient).status_code == 403
    r = client.delete(f"{API}/summary/shares/{share['id']}", headers=patient)
    assert r.status_code == 200, r.text
    _assert_off(client, share)


def test_link_of_an_inactive_owner_is_not_available(
    client: TestClient, db: Session, patient: Headers
) -> None:
    share = _share(client, patient)
    db.execute(
        text(
            'UPDATE "user" SET is_active = false WHERE id = '
            "(SELECT user_id FROM share_link WHERE id = :id)"
        ),
        {"id": share["id"]},
    )
    db.commit()
    r = client.post(f"{API}/shared/open", json={"token": _token(share)})
    unknown = client.post(f"{API}/shared/open", json={"token": "no-existe"})
    assert r.status_code == unknown.status_code == 404
    assert r.json() == unknown.json()


# Second review round: what still got past the warning, the matcher and the PATCH.


def _share_response(client: TestClient, headers: Headers, *exclude: str) -> Any:
    return client.post(
        f"{API}/summary/share",
        headers=headers,
        json={"format": "link", "exclude": list(exclude)},
    )


def test_allergy_naming_what_was_left_out_asks_first(
    client: TestClient, patient: Headers
) -> None:
    record = _prescription(client, patient, SERTRALINE, LEVOTHYROXINE)
    allergy = "Sertralina: síndrome serotoninérgico"
    r = client.put(f"{API}/profile", headers=patient, json={"allergies": allergy})
    assert r.status_code == 200, r.text
    r = _share_response(client, patient, record["medicines"][0]["id"])
    assert r.status_code == 409, r.text
    assert r.json()["detail"]["texts"] == [allergy]


def test_shared_medicine_name_naming_excluded_condition_asks_first(
    client: TestClient, patient: Headers
) -> None:
    anxiety = _chronic(client, patient, condition="anxiety")
    _prescription(client, patient, {"name": "Gotas para la ansiedad"})
    r = _share_response(client, patient, anxiety)
    assert r.status_code == 409, r.text
    assert r.json()["detail"]["texts"] == ["Gotas para la ansiedad"]


@pytest.mark.parametrize(
    ("excluded", "other"),
    [
        ("Sertralina (Altruline)", "Sertralina"),
        ("Sertralina 50 mg", "Sertralina 100 mg"),
    ],
)
def test_same_drug_under_a_shorter_or_different_name_asks_first(
    client: TestClient, patient: Headers, excluded: str, other: str
) -> None:
    record = _prescription(client, patient, {"name": excluded, "sensitive": True})
    _prescription(client, patient, {"name": other})
    r = _share_response(client, patient, record["medicines"][0]["id"])
    assert r.status_code == 409, r.text
    assert r.json()["detail"]["texts"] == [other]


@pytest.mark.parametrize(
    ("condition", "mention"),
    [
        ("epilepsy", "Crisis epilépticas"),
        ("bipolar_disorder", "episodios bipolares"),
        ("depression", "episodios depresivos"),
        ("type2_diabetes", "grupo de diabéticos"),
        ("type2_diabetes", "control de DM2"),
        ("hypertension", "control de HTA"),
        ("substance_use", "uso de droga"),
    ],
)
def test_plurals_and_abbreviations_of_an_excluded_condition_are_blanked(
    client: TestClient, patient: Headers, condition: str, mention: str
) -> None:
    excluded = _chronic(client, patient, condition=condition, sensitive=True)
    _chronic(client, patient, condition="arthritis", treatment=mention)
    opened = _open(client, _share(client, patient, excluded))
    assert [c["treatment"] for c in opened["summary"]["chronic"]] == [None]


def test_renaming_a_sensitive_medicine_with_its_dose_keeps_the_mark(
    client: TestClient, patient: Headers
) -> None:
    record = _prescription(client, patient, SERTRALINE, LEVOTHYROXINE)
    r = client.patch(
        f"{API}/health-records/{record['id']}",
        headers=patient,
        json={"medicines": [{"name": "Sertralina 100 mg"}, {"name": "Levotiroxina"}]},
    )
    assert r.status_code == 200, r.text
    assert [m["sensitive"] for m in r.json()["medicines"]] == [True, False]
