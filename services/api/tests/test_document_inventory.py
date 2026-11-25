from test_ingestion import (
    ENGINEERING,
    SUPPORT,
    accept,
    run_worker,
    safe_error,
    upload,
    validate,
)


def inventory(client, headers=ENGINEERING, **params):
    response = client.get("/v1/documents", headers=headers, params=params)
    assert response.status_code == 200, response.text
    result = response.json()
    validate("DocumentPage", result)
    return result


def test_inventory_tracks_visible_versions_indexing_and_deletion(service):
    _, client = service
    safe_error(client.get("/v1/documents"), 401, "unauthenticated")
    safe_error(
        client.get("/v1/documents?cursor=invalid", headers=ENGINEERING),
        422,
        "unprocessable",
    )
    accept(upload(client, "markdown", b"# First version", "inventory-first"))
    [pending] = inventory(client)["items"]
    assert pending["status"] == "indexing"
    assert pending["active_version_id"] is None
    assert pending["replacement_format"] == "markdown"
    assert inventory(client, SUPPORT)["items"] == []
    run_worker()
    [indexed] = inventory(client)["items"]
    assert indexed["status"] == "indexed"
    assert indexed["active_version_id"]

    accept(upload(client, "markdown", b"# Second version", "inventory-first"))
    [replacing] = inventory(client)["items"]
    assert replacing["status"] == "indexing"
    assert replacing["active_version_id"] == indexed["active_version_id"]
    run_worker()
    [replaced] = inventory(client)["items"]
    assert replaced["id"] == indexed["id"]
    assert replaced["active_version_id"] != indexed["active_version_id"]

    accept(upload(client, "text", b"Another document", "inventory-second"))
    first = inventory(client, limit=1)
    second = inventory(client, limit=1, cursor=first["next_cursor"])
    assert len(first["items"]) == len(second["items"]) == 1
    assert first["items"][0]["id"] != second["items"][0]["id"]
    assert second["next_cursor"] is None
    assert (
        client.delete(
            f"/v1/documents/{replaced['id']}", headers=ENGINEERING
        ).status_code
        == 202
    )
    assert [item["source_key"] for item in inventory(client)["items"]] == [
        "inventory-second"
    ]
