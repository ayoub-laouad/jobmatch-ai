def test_register_login_me(client):
    r = client.post("/api/auth/register", json={"email": "Ayoub@Test.ma", "password": "motdepasse123",
                                                "full_name": "Ayoub Laouad"})
    assert r.status_code == 201
    assert r.json()["user"]["email"] == "ayoub@test.ma"

    assert client.post("/api/auth/register", json={"email": "ayoub@test.ma", "password": "autre12345"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "ayoub@test.ma", "password": "mauvais123"}).status_code == 401

    token = client.post("/api/auth/login", json={"email": "ayoub@test.ma", "password": "motdepasse123"}).json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["full_name"] == "Ayoub Laouad"

    profile = client.get("/api/profile", headers={"Authorization": f"Bearer {token}"}).json()
    assert profile["profile"]["first_name"] == "Ayoub" and profile["profile"]["last_name"] == "Laouad"


def test_requires_auth(client):
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/profile", headers={"Authorization": "Bearer faux"}).status_code == 401


def test_short_password_rejected(client):
    r = client.post("/api/auth/register", json={"email": "x@test.ma", "password": "court"})
    assert r.status_code == 422


def test_profile_update_and_validation(client, auth):
    r = client.put("/api/profile", headers=auth, json={"first_name": "Ayoub", "phone": "+212 6 12 34 56 78",
                                                       "city": "Rabat", "desired_titles": ["Data Scientist"]})
    assert r.status_code == 200
    assert r.json()["profile"]["city"] == "Rabat"
    assert client.put("/api/profile", headers=auth, json={"phone": "abc"}).status_code == 422
    assert client.put("/api/profile", headers=auth, json={"email": "pas-un-email"}).status_code == 422


def test_skills_normalized_and_deduplicated(client, auth):
    r = client.post("/api/profile/skills", headers=auth, json={"name": "reactjs", "level": "advanced"})
    assert r.status_code == 201 and r.json()["name"] == "React" and r.json()["category"] == "technical"
    assert client.post("/api/profile/skills", headers=auth, json={"name": "React.js"}).status_code == 409
    sid = r.json()["id"]
    assert client.patch(f"/api/profile/skills/{sid}", headers=auth, json={"level": "expert"}).json()["level"] == "expert"
    assert client.delete(f"/api/profile/skills/{sid}", headers=auth).status_code == 204


def test_skill_suggestions_from_implied_and_text(client, auth):
    client.post("/api/profile/skills", headers=auth, json={"name": "Django"})
    client.post("/api/profile/experiences", headers=auth, json={
        "title": "Développeur backend", "company": "Acme", "start_date": "2022-01", "current": True,
        "description": "API sur PostgreSQL, déploiement avec Docker"})
    names = {s["name"] for s in client.get("/api/profile/skills/suggestions", headers=auth).json()}
    assert {"Python", "PostgreSQL", "Docker"} <= names


def test_experience_chronology_and_years(client, auth):
    bad = client.post("/api/profile/experiences", headers=auth, json={
        "title": "Dev", "start_date": "2023-05", "end_date": "2022-01"})
    assert bad.status_code == 422
    for start, end in [("2019-01", "2020-12"), ("2020-07", "2021-12")]:  # chevauchement de 6 mois
        assert client.post("/api/profile/experiences", headers=auth,
                           json={"title": "Dev", "start_date": start, "end_date": end}).status_code == 201
    assert client.get("/api/profile", headers=auth).json()["years_of_experience"] == 3.0


def test_cannot_touch_other_users_items(client, auth):
    exp_id = client.post("/api/profile/experiences", headers=auth, json={"title": "Dev"}).json()["id"]
    other = client.post("/api/auth/register", json={"email": "intrus@test.ma", "password": "motdepasse123"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.delete(f"/api/profile/experiences/{exp_id}", headers=h2).status_code == 404


def test_skill_search(client):
    res = client.get("/api/profile/skills/search", params={"q": "postg"}).json()
    assert res[0]["name"] == "PostgreSQL"
