"""
Patient profile test suite.

Covers:
- Authentication and role-based authorization (401 / 403 for doctor/admin)
- Profile creation, retrieval, full replacement (PUT), and partial update (PATCH)
- Missing profile handling (404) and duplicate profile creation (409)
- Cross-patient data isolation and rejection of injected ownership fields
- Input validation for blood groups, date of birth, phone numbers, and text fields
"""

from datetime import date, timedelta

from app.core.security import hash_password
from app.models.patient_profile import PatientProfile
from app.models.user import User, UserRole


# --- helpers ---------------------------------------------------------------

def _create_user(db_session, email: str, password: str, role: UserRole) -> User:
    user = User(email=email, password_hash=hash_password(password), role=role)
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _register_and_login_patient(client, email: str, password: str = "SecurePass123") -> tuple[dict, str]:
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
    )
    assert reg_resp.status_code == 201
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200
    body = login_resp.json()
    return body["user"], body["access_token"]


def _login_user(client, email: str, password: str = "SecurePass123") -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


VALID_PROFILE_PAYLOAD = {
    "date_of_birth": "1990-05-15",
    "blood_group": "O+",
    "phone_number": "+1-555-234-5678",
    "address": "123 Wellness Ave, Suite 4B",
    "emergency_contact_name": "Jane Doe",
    "emergency_contact_phone": "+1-555-987-6543",
}


# --- 1. authentication & role authorization --------------------------------

def test_profile_endpoints_require_authentication(client):
    assert client.get("/api/v1/patients/me/profile").status_code == 401
    assert client.post("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD).status_code == 401
    assert client.put("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD).status_code == 401
    assert client.patch("/api/v1/patients/me/profile", json={"blood_group": "A+"}).status_code == 401


def test_profile_endpoints_reject_invalid_token(client):
    headers = _auth_headers("invalid.jwt.token")
    assert client.get("/api/v1/patients/me/profile", headers=headers).status_code == 401


def test_doctor_cannot_access_or_modify_patient_profile(client, db_session):
    _create_user(db_session, "doc-profile-test@example.com", "SecurePass123", UserRole.DOCTOR)
    token = _login_user(client, "doc-profile-test@example.com")
    headers = _auth_headers(token)

    assert client.get("/api/v1/patients/me/profile", headers=headers).status_code == 403
    assert client.post("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD, headers=headers).status_code == 403
    assert client.put("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD, headers=headers).status_code == 403
    assert client.patch("/api/v1/patients/me/profile", json={"blood_group": "A+"}, headers=headers).status_code == 403


def test_admin_cannot_access_or_modify_patient_profile(client, db_session):
    _create_user(db_session, "admin-profile-test@example.com", "SecurePass123", UserRole.ADMIN)
    token = _login_user(client, "admin-profile-test@example.com")
    headers = _auth_headers(token)

    assert client.get("/api/v1/patients/me/profile", headers=headers).status_code == 403
    assert client.post("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD, headers=headers).status_code == 403
    assert client.put("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD, headers=headers).status_code == 403
    assert client.patch("/api/v1/patients/me/profile", json={"blood_group": "A+"}, headers=headers).status_code == 403


# --- 2. creation & duplicate handling --------------------------------------

def test_patient_can_create_own_profile(client, db_session):
    user, token = _register_and_login_patient(client, "create-profile@example.com")
    payload = {**VALID_PROFILE_PAYLOAD, "blood_group": " ab+ "}

    response = client.post(
        "/api/v1/patients/me/profile",
        json=payload,
        headers=_auth_headers(token),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["user_id"] == user["id"]
    assert body["date_of_birth"] == "1990-05-15"
    assert body["blood_group"] == "AB+"
    assert body["phone_number"] == "+1-555-234-5678"
    assert body["address"] == "123 Wellness Ave, Suite 4B"
    assert body["emergency_contact_name"] == "Jane Doe"
    assert body["emergency_contact_phone"] == "+1-555-987-6543"
    assert "id" in body
    assert "created_at" in body
    assert "updated_at" in body

    stored_user = db_session.query(User).filter(User.email == "create-profile@example.com").first()
    assert stored_user is not None
    assert stored_user.patient_profile is not None
    assert str(stored_user.patient_profile.id) == body["id"]


def test_patient_can_create_partial_profile(client):
    user, token = _register_and_login_patient(client, "partial-profile@example.com")

    response = client.post(
        "/api/v1/patients/me/profile",
        json={"blood_group": "A-", "phone_number": "9876543210"},
        headers=_auth_headers(token),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["user_id"] == user["id"]
    assert body["blood_group"] == "A-"
    assert body["phone_number"] == "9876543210"
    assert body["date_of_birth"] is None
    assert body["address"] is None
    assert body["emergency_contact_name"] is None
    assert body["emergency_contact_phone"] is None


def test_duplicate_profile_creation_fails_with_409(client):
    _, token = _register_and_login_patient(client, "dup-profile@example.com")
    headers = _auth_headers(token)

    first = client.post("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD, headers=headers)
    assert first.status_code == 201

    second = client.post("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD, headers=headers)
    assert second.status_code == 409


# --- 3. retrieval & missing profile handling -------------------------------

def test_get_missing_profile_returns_404(client):
    _, token = _register_and_login_patient(client, "missing-get@example.com")
    response = client.get("/api/v1/patients/me/profile", headers=_auth_headers(token))
    assert response.status_code == 404


def test_patient_can_retrieve_own_profile(client):
    user, token = _register_and_login_patient(client, "get-own@example.com")
    headers = _auth_headers(token)

    create_resp = client.post("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD, headers=headers)
    assert create_resp.status_code == 201

    get_resp = client.get("/api/v1/patients/me/profile", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == create_resp.json()["id"]
    assert get_resp.json()["user_id"] == user["id"]


# --- 4. updating (PUT & PATCH) ---------------------------------------------

def test_update_missing_profile_returns_404(client):
    _, token = _register_and_login_patient(client, "missing-update@example.com")
    headers = _auth_headers(token)

    assert client.put("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD, headers=headers).status_code == 404
    assert client.patch("/api/v1/patients/me/profile", json={"blood_group": "B+"}, headers=headers).status_code == 404


def test_patient_can_patch_own_profile(client):
    _, token = _register_and_login_patient(client, "patch-own@example.com")
    headers = _auth_headers(token)

    client.post("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD, headers=headers)

    patch_resp = client.patch(
        "/api/v1/patients/me/profile",
        json={"phone_number": "+1-555-000-1111", "blood_group": "B-"},
        headers=headers,
    )
    assert patch_resp.status_code == 200
    body = patch_resp.json()
    assert body["phone_number"] == "+1-555-000-1111"
    assert body["blood_group"] == "B-"
    # Unchanged fields are preserved
    assert body["address"] == VALID_PROFILE_PAYLOAD["address"]
    assert body["emergency_contact_name"] == VALID_PROFILE_PAYLOAD["emergency_contact_name"]


def test_patient_can_replace_own_profile_with_put(client):
    _, token = _register_and_login_patient(client, "put-own@example.com")
    headers = _auth_headers(token)

    client.post("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD, headers=headers)

    put_resp = client.put(
        "/api/v1/patients/me/profile",
        json={"blood_group": "O-", "phone_number": "1234567890"},
        headers=headers,
    )
    assert put_resp.status_code == 200
    body = put_resp.json()
    assert body["blood_group"] == "O-"
    assert body["phone_number"] == "1234567890"
    assert body["address"] is None
    assert body["emergency_contact_name"] is None


# --- 5. cross-patient isolation & ownership safety -------------------------

def test_patient_cannot_access_or_modify_another_patients_profile(client, db_session):
    user_a, token_a = _register_and_login_patient(client, "patient-a@example.com")
    user_b, token_b = _register_and_login_patient(client, "patient-b@example.com")

    headers_a = _auth_headers(token_a)
    headers_b = _auth_headers(token_b)

    create_a = client.post("/api/v1/patients/me/profile", json=VALID_PROFILE_PAYLOAD, headers=headers_a)
    assert create_a.status_code == 201

    # Patient B has no profile of their own and cannot see or modify Patient A's
    assert client.get("/api/v1/patients/me/profile", headers=headers_b).status_code == 404
    assert client.patch("/api/v1/patients/me/profile", json={"blood_group": "A+"}, headers=headers_b).status_code == 404

    # Patient B creates and updates their own profile; Patient A's remains untouched
    create_b = client.post(
        "/api/v1/patients/me/profile",
        json={"blood_group": "A+", "phone_number": "+1-555-777-8888"},
        headers=headers_b,
    )
    assert create_b.status_code == 201
    assert create_b.json()["user_id"] == user_b["id"]

    get_a = client.get("/api/v1/patients/me/profile", headers=headers_a)
    assert get_a.status_code == 200
    assert get_a.json()["user_id"] == user_a["id"]
    assert get_a.json()["blood_group"] == "O+"
    assert db_session.query(PatientProfile).count() >= 2


def test_profile_rejects_injected_user_id_or_id(client):
    user_a, _ = _register_and_login_patient(client, "target-user@example.com")
    _, token_b = _register_and_login_patient(client, "attacker-user@example.com")

    payload = {**VALID_PROFILE_PAYLOAD, "user_id": user_a["id"]}
    resp = client.post(
        "/api/v1/patients/me/profile",
        json=payload,
        headers=_auth_headers(token_b),
    )
    assert resp.status_code == 422


# --- 6. input validation ---------------------------------------------------

def test_valid_blood_groups_accepted(client):
    _, token = _register_and_login_patient(client, "valid-bg@example.com")
    headers = _auth_headers(token)
    assert client.post("/api/v1/patients/me/profile", json={"blood_group": "A+"}, headers=headers).status_code == 201

    for bg in ("A-", "B+", "B-", "AB+", "AB-", "O+", "O-"):
        resp = client.patch("/api/v1/patients/me/profile", json={"blood_group": bg}, headers=headers)
        assert resp.status_code == 200
        assert resp.json()["blood_group"] == bg


def test_invalid_blood_group_rejected(client):
    _, token = _register_and_login_patient(client, "invalid-bg@example.com")
    headers = _auth_headers(token)

    for bad_bg in ("XYZ", "AB", "O", "", "A++"):
        resp = client.post("/api/v1/patients/me/profile", json={"blood_group": bad_bg}, headers=headers)
        assert resp.status_code == 422


def test_invalid_date_of_birth_rejected(client):
    _, token = _register_and_login_patient(client, "invalid-dob@example.com")
    headers = _auth_headers(token)

    future_dob = (date.today() + timedelta(days=1)).isoformat()
    assert client.post("/api/v1/patients/me/profile", json={"date_of_birth": future_dob}, headers=headers).status_code == 422
    assert client.post("/api/v1/patients/me/profile", json={"date_of_birth": "1850-01-01"}, headers=headers).status_code == 422


def test_invalid_contact_fields_rejected(client):
    _, token = _register_and_login_patient(client, "invalid-contact@example.com")
    headers = _auth_headers(token)

    for bad_phone in ("123", "not-a-phone", "+12345678901234567890", "   "):
        assert client.post("/api/v1/patients/me/profile", json={"phone_number": bad_phone}, headers=headers).status_code == 422
        assert client.post("/api/v1/patients/me/profile", json={"emergency_contact_phone": bad_phone}, headers=headers).status_code == 422

    assert client.post("/api/v1/patients/me/profile", json={"emergency_contact_name": "   "}, headers=headers).status_code == 422
    assert client.post("/api/v1/patients/me/profile", json={"emergency_contact_name": "A"}, headers=headers).status_code == 422
    assert client.post("/api/v1/patients/me/profile", json={"address": "  "}, headers=headers).status_code == 422
