from test_recipes import client, recipe_data


def public_list(client, expected_cache):
    response = client.get("/recipes")

    assert response.status_code == 200
    assert response.headers["X-Cache"] == expected_cache

    return {
        recipe["id"]: recipe
        for recipe in response.get_json()
    }


def test_cache_hit_and_miss(client, recipe_data):
    headers, ids = recipe_data

    cold = public_list(client, "MISS")
    warm = public_list(client, "HIT")

    assert cold == warm
    assert ids["public"] in warm
    assert ids["private"] not in warm

    print("\nGET: MISS -> HIT")
    print("Response equality verified.")


def test_authenticated_cache_bypass(client, recipe_data):
    headers, ids = recipe_data

    public_list(client, "MISS")

    for identity in ("owner", "other", "admin"):
        response = client.get(
            "/recipes",
            headers=headers[identity]
        )

        assert response.status_code == 200
        assert response.headers["X-Cache"] == "BYPASS"

        visible_ids = {
            recipe["id"]
            for recipe in response.get_json()
        }

        if identity in ("owner", "admin"):
            assert ids["private"] in visible_ids
        else:
            assert ids["private"] not in visible_ids

        print(f"\n{identity}: BYPASS")

    response = client.get(
        "/recipes",
        headers={"Authorization": "Bearer invalid"}
    )

    assert response.headers["X-Cache"] == "BYPASS"

    assert ids["private"] not in {
        recipe["id"]
        for recipe in response.get_json()
    }

    public = public_list(client, "HIT")

    assert ids["private"] not in public

    print("Private recipe leakage: NONE")


def test_create_invalidates_cache(client, recipe_data):
    headers, ids = recipe_data

    public_list(client, "MISS")
    public_list(client, "HIT")

    response = client.post(
        "/recipes",
        headers=headers["owner"],
        json={
            "title": "New cached recipe",
            "ingredients": "flour",
            "is_public": True
        }
    )

    assert response.status_code == 201

    new_id = response.get_json()["id"]

    refreshed = public_list(client, "MISS")

    assert new_id in refreshed

    public_list(client, "HIT")

    print("\nGET MISS -> GET HIT -> POST 201")
    print("-> GET MISS -> GET HIT")
    print("New recipe visible immediately.")


def test_update_invalidates_cache(client, recipe_data):
    headers, ids = recipe_data

    public_list(client, "MISS")
    public_list(client, "HIT")

    response = client.patch(
        f"/recipes/{ids['public']}",
        headers=headers["owner"],
        json={"title": "Updated public recipe"}
    )

    assert response.status_code == 200

    refreshed = public_list(client, "MISS")

    assert refreshed[ids["public"]]["title"] == (
        "Updated public recipe"
    )

    public_list(client, "HIT")

    print("\nGET MISS -> GET HIT -> PATCH 200")
    print("-> GET MISS -> GET HIT")
    print("Updated title visible immediately.")


def test_delete_invalidates_cache(client, recipe_data):
    headers, ids = recipe_data

    public_list(client, "MISS")
    public_list(client, "HIT")

    response = client.delete(
        f"/recipes/{ids['public']}",
        headers=headers["owner"]
    )

    assert response.status_code == 204

    refreshed = public_list(client, "MISS")

    assert ids["public"] not in refreshed

    public_list(client, "HIT")

    print("\nGET MISS -> GET HIT -> DELETE 204")
    print("-> GET MISS -> GET HIT")
    print("Deleted recipe removed immediately.")


def test_visibility_invalidates_cache(client, recipe_data):
    headers, ids = recipe_data

    public_list(client, "MISS")

    warm = public_list(client, "HIT")

    assert ids["public"] in warm

    # Unauthorized write must not invalidate.
    denied = client.patch(
        f"/recipes/{ids['public']}",
        headers=headers["other"],
        json={"is_public": False}
    )

    assert denied.status_code == 403

    public_list(client, "HIT")

    # Authorized visibility change must invalidate.
    response = client.patch(
        f"/recipes/{ids['public']}",
        headers=headers["owner"],
        json={"is_public": False}
    )

    assert response.status_code == 200

    refreshed = public_list(client, "MISS")

    assert ids["public"] not in refreshed
    assert ids["private"] not in refreshed

    public_list(client, "HIT")

    owner = client.get(
        "/recipes",
        headers=headers["owner"]
    )

    assert owner.headers["X-Cache"] == "BYPASS"

    assert ids["public"] in {
        recipe["id"]
        for recipe in owner.get_json()
    }

    print("\nGET MISS -> GET HIT -> PATCH 403")
    print("-> GET HIT -> PATCH 200 -> GET MISS")
    print("-> GET HIT -> owner GET BYPASS")
    print("Private visibility protected.")
