from test_ingestion import ENGINEERING, SUPPORT, safe_error, validate
from test_retrieval import ingest

from p03.db import connect

QUESTION = "What is the Receipt delivery window?"
SOURCE = "# Synthetic policy\n\nThe Receipt delivery window is fourteen days."


def test_saved_conversation_is_private_and_hides_inaccessible_answers(service):
    settings, client = service
    ingest(client, SOURCE, "receipt-conversation")
    path = "/v1/conversations"
    safe_error(client.get(path), 401, "unauthenticated")
    created = client.post(path, headers=ENGINEERING, json={"question": QUESTION})
    assert created.status_code == 201, created.text
    thread = created.json()
    validate("Conversation", thread)
    assert thread["turns"][0]["answer"]["status"] == "answered"
    thread_path = f"{path}/{thread['id']}"

    response = client.get(path, headers=ENGINEERING)
    validate("ConversationPage", response.json())
    assert [item["id"] for item in response.json()["items"]] == [thread["id"]]
    assert client.get(path, headers=SUPPORT).json()["items"] == []
    safe_error(client.get(thread_path, headers=SUPPORT), 404, "not_found")
    safe_error(
        client.post(
            f"{thread_path}/turns", headers=SUPPORT, json={"question": QUESTION}
        ),
        404,
        "not_found",
    )
    assert client.get(thread_path, headers=ENGINEERING).json() == thread

    appended = client.post(
        f"{thread_path}/turns", headers=ENGINEERING, json={"question": "What is it?"}
    )
    assert appended.status_code == 200
    assert len(appended.json()["turns"]) == 2
    assert appended.json()["turns"][1]["answer"]["status"] == "answered"

    ingest(client, SOURCE.replace("fourteen", "seven"), "receipt-conversation")
    assert [
        turn["answer"]
        for turn in client.get(thread_path, headers=ENGINEERING).json()["turns"]
    ] == [
        None,
        None,
    ]
    refreshed = client.post(
        f"{thread_path}/turns", headers=ENGINEERING, json={"question": QUESTION}
    ).json()
    assert "seven days" in refreshed["turns"][-1]["answer"]["claims"][0]["text"]
    with connect(settings) as conn:
        conn.execute("DELETE FROM document_grants")
    assert all(
        turn["answer"] is None
        for turn in client.get(thread_path, headers=ENGINEERING).json()["turns"]
    )
