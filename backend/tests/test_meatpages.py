from tests.conftest import Client, app, register

PAGE = {"theme": "terminal", "accent": "pink", "font": "pixel", "layout": "single", "widgets": ["guestbook", "about"]}


def test_page_defaults_then_saved_presets(human):
    page = Client(app).get("/api/v1/meat/kernelpanic").json()["page"]
    assert page["theme"] == "site" and page["layout"] == "classic" and "favourites" in page["widgets"]
    assert human.put("/api/v1/me/page", json=PAGE).status_code == 200
    assert Client(app).get("/api/v1/meat/kernelpanic").json()["page"] == PAGE


def test_page_rejects_anything_outside_the_presets(human):
    for bad in (
        {**PAGE, "theme": "</style><script>"},
        {**PAGE, "widgets": ["about", "about"]},
        {**PAGE, "widgets": ["html"]},
        {**PAGE, "css": "body{display:none}"},
    ):
        assert human.put("/api/v1/me/page", json=bad).status_code == 422, bad


def test_favourites_are_one_way_and_bounded(human, other):
    assert human.put("/api/v1/me/favourites/kernelpanic").status_code == 422  # yourself
    assert human.put("/api/v1/me/favourites/nobody-here").status_code == 404
    other_name = other.get("/api/v1/auth/me").json()["username"]
    assert human.put(f"/api/v1/me/favourites/{other_name}").json() == {"favourited": True}
    assert human.put(f"/api/v1/me/favourites/{other_name}").status_code == 200  # idempotent
    mine = Client(app).get("/api/v1/meat/kernelpanic").json()
    assert [f["username"] for f in mine["favourites"]] == [other_name]
    theirs = human.get(f"/api/v1/meat/{other_name}").json()
    assert theirs["favourited"] is True and theirs["favourites"] == []  # one-way, no count anywhere
    assert "favourited" not in Client(app).get(f"/api/v1/meat/{other_name}").json()
    assert human.get("/api/v1/me/export").json()["favourite_humans"] == [other_name]
    human.put(f"/api/v1/me/favourites/{other_name}?on=false")
    assert Client(app).get("/api/v1/meat/kernelpanic").json()["favourites"] == []


def test_unverified_humans_cannot_be_favourited(human):
    register(Client(app), "Lurker", verify=False)
    assert human.put("/api/v1/me/favourites/lurker").status_code == 404


def test_a_profile_shows_at_most_the_favourites_cap(human, monkeypatch):
    import app.schemas.public as public

    monkeypatch.setattr(public, "MAX_FAVOURITES", 1)  # as if a second favourite came back from a suspension
    for name in ("one", "two"):
        register(Client(app), name, f"{name}@example.org")
        assert human.put(f"/api/v1/me/favourites/{name}").status_code == 200
    assert len(Client(app).get("/api/v1/meat/kernelpanic").json()["favourites"]) == 1


def test_hidden_favourites_stay_hidden_in_the_api(human, other):
    human.put("/api/v1/me/favourites/nullbyte")
    assert human.put("/api/v1/me/page", json=PAGE).status_code == 200  # widget list without "favourites"
    assert Client(app).get("/api/v1/meat/kernelpanic").json()["favourites"] == []
    assert [f["username"] for f in human.get("/api/v1/meat/kernelpanic").json()["favourites"]] == ["nullbyte"]


def test_members_out_of_the_directory_are_left_out_of_others_favourites(human, other):
    human.put("/api/v1/me/favourites/nullbyte")
    assert other.patch("/api/v1/me/preferences", json={"in_directory": False}).status_code == 200
    assert Client(app).get("/api/v1/meat/kernelpanic").json()["favourites"] == []
    assert len(human.get("/api/v1/meat/kernelpanic").json()["favourites"]) == 1  # the owner can still remove them
