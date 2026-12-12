def test_phase4_copilot_tool_calling_and_multilingual(client):
    queries = [
        ("Find me a container from Delhi to Chennai.", "SEARCH_CONTAINER", "searchContainers"),
        ("How much space is left in container CTR0228?", "CHECK_CONTAINER_SPACE", "getContainerSpace"),
        ("Can Electronics and Machinery Parts travel together in the same container?", "CHECK_COMPATIBILITY", "calculateCompatibility"),
        ("Show me the cheapest route from Chennai to Tuticorin.", "ROUTE_OPTIMIZATION", "optimizeRoute"),
        ("What is the status of my shipment?", "TRACK_SHIPMENT", "getShipmentStatus"),
        ("I want to send 200 kg of Frozen Seafood from Ahmedabad to Chennai next week.", "CREATE_SHIPMENT_REQUEST", "createShipmentRequest"),
        ("En shipment எங்க இருக்கு இப்போ?", "TRACK_SHIPMENT", "getShipmentStatus"),
        ("Container CTR0102-ல எவ்வளவு space இருக்கு?", "CHECK_CONTAINER_SPACE", "getContainerSpace"),
        ("Chennai-ல இருந்து Mumbai-க்கு 300 kg auto parts அனுப்பணும்.", "CREATE_SHIPMENT_REQUEST", "createShipmentRequest"),
        ("What happens if cargo is hazardous?", "FAQ_RAG", "searchLogisticsKnowledge"),
    ]
    for msg, expected_intent, expected_tool in queries:
        r = client.post("/copilot/query", json={"message": msg})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["intent"] == expected_intent, f"{msg} -> {body}"
        assert body["tool_called"] == expected_tool
        assert body["response_text"]
        print(f"[PHASE 4] '{msg}' -> {body['intent']} / {body['tool_called']}")

    eval_resp = client.post("/copilot/evaluate")
    assert eval_resp.status_code == 200
    eval_data = eval_resp.json()
    print(f"[PHASE 4] Copilot dataset evaluation: {eval_data}")
    assert eval_data["english_tool_routing_accuracy_pct"] >= 99.0
    assert eval_data["multilingual_intent_accuracy_pct"] >= 99.0
