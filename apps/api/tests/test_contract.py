"""Validate the published contract independently of any in-progress route implementation."""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import validate

CONTRACT = Path(__file__).resolve().parents[3] / "contracts" / "v1.openapi.json"
ROUTES = {
    "/health": {"get"},
    "/config": {"get"},
    "/auth/demo-login": {"post"},
    "/auth/login": {"post"},
    "/auth/refresh": {"post"},
    "/auth/logout": {"post"},
    "/menu/items": {"get"},
    "/tables": {"get"},
    "/tables/{table_id}/sessions": {"post"},
    "/sessions/{session_id}": {"get"},
    "/sessions/{session_id}/drafts": {"post"},
    "/drafts/{id}": {"get", "patch"},
    "/drafts/{id}/confirm": {"post"},
    "/kitchen/orders": {"get"},
    "/events": {"get"},
    "/orders/{id}/status": {"patch"},
    "/orders/{id}/events/{event_id}/ack": {"post"},
    "/sessions/{id}/end": {"post"},
    "/sessions/{id}/recordings": {"post"},
    "/recordings/{id}": {"get", "delete"},
    "/recordings/{id}/transcript": {"post"},
    "/recordings/{id}/reprocess": {"post"},
    "/recordings/{id}/audio": {"get"},
}


@pytest.fixture(scope="module")
def spec():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


def resolve(document, value):
    while "$ref" in value:
        prefix, pointer = value["$ref"].split("#/", 1)
        assert prefix == "", "The published contract must resolve offline"
        value = document
        for part in pointer.split("/"):
            value = value[part.replace("~1", "/").replace("~0", "~")]
    return value


def test_openapi_document_and_interface(spec):
    validate(spec)
    assert spec["openapi"].startswith("3.1.")
    assert any(server["url"] == "/api/v1" for server in spec["servers"])
    for path, methods in ROUTES.items():
        assert methods <= spec["paths"][path].keys(), path
        for method in methods:
            assert spec["paths"][path][method]["operationId"]

    socket = spec["x-websocket"]
    assert socket["path"] == "/ws"
    assert resolve(spec, socket["client_message"])["type"] == "object"
    assert resolve(spec, socket["server_message"])["type"] == "object"


def test_idempotent_writes_and_audio_transport(spec):
    for path in ("/drafts/{id}/confirm", "/sessions/{id}/recordings"):
        route = spec["paths"][path]
        parameters = [
            resolve(spec, parameter)
            for parameter in (*route.get("parameters", []), *route["post"].get("parameters", []))
        ]
        assert any(
            parameter["in"] == "header"
            and parameter["name"].lower() == "idempotency-key"
            and parameter["required"]
            for parameter in parameters
        ), path
    upload = spec["paths"]["/sessions/{id}/recordings"]["post"]
    assert "multipart/form-data" in resolve(spec, upload["requestBody"])["content"]
    playback = spec["paths"]["/recordings/{id}/audio"]["get"]
    assert {"200", "206", "416"} <= playback["responses"].keys()


@pytest.mark.parametrize(
    ("service", "provider", "fallback"),
    [
        ("speech", "sarvam", "manual"),
        ("extraction", "gemini", "rules"),
        ("storage", "supabase", "local"),
    ],
)
def test_config_reports_provider_availability_and_active_backend(spec, service, provider, fallback):
    schema = spec["components"]["schemas"]["ServiceConfig"]["properties"][service]
    validator = Draft202012Validator({"components": spec["components"], "allOf": [schema]})
    for state, backend in (
        ("available", provider),
        ("key_missing", fallback),
        ("unavailable", fallback),
    ):
        assert validator.is_valid({"provider_status": state, "active_backend": backend})
    assert not validator.is_valid({"provider_status": "unavailable", "active_backend": provider})
    assert not validator.is_valid({"provider_status": "key_missing", "active_backend": provider})
    assert not validator.is_valid({"provider_status": "available", "active_backend": fallback})
    assert not validator.is_valid({"active_backend": fallback})


def test_all_fixture_bodies_validate_against_their_published_response(spec):
    directory = CONTRACT.parent / "fixtures"
    examples_seen = set()
    represented = set()
    formats = FormatChecker()
    for path, route in spec["paths"].items():
        for method, operation in route.items():
            if method not in {"get", "post", "patch", "put", "delete"}:
                continue
            for status, response in operation["responses"].items():
                content = resolve(spec, response).get("content", {}).get("application/json")
                if not content:
                    continue
                for example in content.get("examples", {}).values():
                    external = resolve(spec, example).get("externalValue")
                    if not external:
                        continue
                    fixture = (CONTRACT.parent / external).resolve()
                    assert fixture.is_relative_to(directory.resolve()), external
                    instance = json.loads(fixture.read_text(encoding="utf-8"))
                    schema = {"components": spec["components"], "allOf": [content["schema"]]}
                    validator = Draft202012Validator(schema, format_checker=formats)
                    errors = [error.message for error in validator.iter_errors(instance)]
                    assert not errors, (method, path, status, fixture.name, errors)
                    examples_seen.add(fixture)
                    if status.startswith("2"):
                        represented.add(path)

    assert examples_seen == {file.resolve() for file in directory.glob("*.json")}
    for flow in (
        {"/auth/demo-login", "/config", "/tables"},
        {"/drafts/{id}/confirm", "/sessions/{session_id}/drafts", "/kitchen/orders"},
        {"/events", "/orders/{id}/status", "/orders/{id}/events/{event_id}/ack"},
        {"/recordings/{id}", "/recordings/{id}/transcript", "/sessions/{id}/recordings"},
    ):
        assert represented & flow, f"Missing success response fixtures for {flow}"
