import base64
import copy
import json

import httpx2
import pytest

from tests import kit


async def call(tmp_path, answer, tool, *, toolsets="", **arguments):
    seen = []
    async with kit.client(kit.app(tmp_path, lambda r: (seen.append(r), answer)[1], toolsets=toolsets)) as c:
        result = await c.call_tool(tool, arguments, raise_on_error=False)
    return result, seen


OK = httpx2.Response(200, json={})


async def test_a_call_carries_the_persons_token_and_the_specs_api_version(tmp_path):
    _, (request,) = await call(tmp_path, OK, "tags_list", name__icontains="x")
    assert request.url.path == "/api/tags/" and dict(request.url.params) == {"name__icontains": "x"}
    assert request.headers["authorization"] == "Token tok"
    assert request.headers["accept"] == "application/json; version=10"


async def test_fields_are_one_comma_separated_value(tmp_path):
    for tool, extra in [("documents_list", {}), ("documents_retrieve", {"id": 1})]:
        _, (request,) = await call(tmp_path, OK, tool, fields=["id", "title"], **extra)
        assert request.url.params.get_list("fields") == ["id,title"]


async def test_bodies_are_json_where_the_spec_also_offers_a_form(tmp_path):
    _, (request,) = await call(tmp_path, OK, "documents_selection_data_create", documents=[1])
    assert json.loads(request.content) == {"documents": [1]}


async def test_only_deleting_a_note_takes_its_id(tmp_path):
    tools = await kit.tools(kit.app(tmp_path))
    assert set(tools["documents_notes_create"].input_schema["properties"]) >= {"id", "note"}
    assert "id__query" not in tools["documents_notes_list"].input_schema["properties"]
    assert {"id__path", "id__query"} <= set(tools["documents_notes_destroy"].input_schema["properties"])


async def test_processing_a_mail_account_asks_for_no_password(tmp_path):
    tools = await kit.tools(kit.app(tmp_path, toolsets="mail_accounts"))
    assert set(tools["mail_account_process"].input_schema["properties"]) == {"id"}


@pytest.mark.parametrize("mime,kind", [("image/webp", "image"), ("application/pdf", "resource")])
@pytest.mark.parametrize("tool", ["documents_download_retrieve", "documents_preview_retrieve", "documents_thumb_retrieve"])
async def test_files_come_back_as_files(tmp_path, tool, mime, kind):
    result, _ = await call(tmp_path, httpx2.Response(200, content=b"\x89\xffx", headers={"content-type": mime}), tool, id=3)
    assert not result.is_error and result.content[0].type == kind


async def test_an_upload_is_a_multipart_form(tmp_path):
    result, (request,) = await call(
        tmp_path, httpx2.Response(200, json="task-uuid"), "documents_post_document_create", filename="a.pdf",
        content_base64=base64.b64encode(b"%PDF").decode(), title="T", tags=[1, 2], correspondent=7)
    assert not result.is_error and "task-uuid" in result.content[0].text
    body = request.content
    assert b'name="document"; filename="a.pdf"' in body and b"%PDF" in body
    assert body.count(b'name="tags"') == 2 and b'name="correspondent"' in body and b"from_webui" not in body


async def test_an_upload_says_why_paperless_refused(tmp_path):
    result, _ = await call(tmp_path, httpx2.Response(400, json={"document": ["File type not supported"]}),
                           "documents_post_document_create", filename="a.xyz", content_base64="eA==")
    assert result.is_error and "File type not supported" in result.content[0].text


async def test_arrays_scalars_and_empty_answers_pass(tmp_path):
    for answer, tool, args in [(httpx2.Response(200, json=[]), "documents_notes_list", {"id": 1}),
                               (httpx2.Response(200, json=7), "documents_next_asn_retrieve", {}),
                               (httpx2.Response(204), "tags_destroy", {"id": 1})]:
        result, _ = await call(tmp_path, answer, tool, **args)
        assert not result.is_error


@pytest.mark.parametrize("name,hints", [
    ("documents_list", (True, False, True)), ("documents_download_retrieve", (True, False, True)),
    ("documents_selection_data_create", (True, False, True)), ("tags_create", (False, False, False)),
    ("documents_post_document_create", (False, False, False)), ("documents_partial_update", (False, False, True)),
    ("documents_destroy", (False, True, True)), ("bulk_edit", (False, True, False)),
    ("bulk_edit_objects", (False, True, False)), ("documents_delete", (False, True, False)),
    ("trash_create", (False, True, False)), ("documents_rotate", (False, True, False))])
async def test_behaviour_hints(tmp_path, name, hints):
    a = (await kit.tools(kit.app(tmp_path)))[name].annotations
    assert (a.read_only_hint, a.destructive_hint, a.idempotent_hint) == hints


# Tools Sesamcp adds itself, not made from Paperless's spec.
SESAMCP_TOOLS = {"create_upload"}


async def test_every_tool_has_hints_and_a_description_of_its_own(tmp_path):
    for name, tool in (await kit.tools(kit.app(tmp_path, toolsets="all"))).items():
        assert not (tool.annotations.read_only_hint and tool.annotations.destructive_hint), name
        if name in SESAMCP_TOOLS:
            continue  # Sesamcp's own, described there
        assert "\n\n" in tool.description, name
        for boilerplate in ("Django-Guardian", "Mixin to add", "Pass a user object", "Executes "):
            assert boilerplate not in tool.description, name


def test_every_listed_name_is_an_operation():
    ids = {op["operationId"] for item in kit.SPEC["paths"].values() for op in item.values()
           if isinstance(op, dict) and "operationId" in op}
    openapi = kit.service().openapi
    assert set(openapi.guides).union(*openapi.annotation_sets.values()) <= ids


def test_every_overlay_action_finds_its_target(caplog):
    import yaml
    from sesamcp.tools.overlay import apply_overlay
    apply_overlay(copy.deepcopy(kit.SPEC), yaml.safe_load((kit.CONFIG / "overlay.yaml").read_text()))
    assert "matches nothing" not in caplog.text


async def test_descriptions_say_how_to_stay_small_and_what_is_final(tmp_path):
    tools = await kit.tools(kit.app(tmp_path))
    assert tools["documents_list"].description.startswith("GET /api/documents/\n\n")
    assert "`fields`" in tools["documents_list"].description
    assert "Deletes permanently" in tools["tags_destroy"].description
    assert "Deletes permanently" not in tools["documents_destroy"].description  # it goes to the trash
    assert "`task_id`" in tools["bulk_edit"].description and "`task_id`" in kit.service().instructions


# --- which tools ---------------------------------------------------------------------------------

async def test_the_default_tools(tmp_path):
    names = set(await kit.tools(kit.app(tmp_path)))
    assert {"documents_list", "documents_post_document_create", "documents_update_version"} <= names
    assert not {n for n in names if n.startswith(("users", "mail_", "workflow"))}


async def test_no_toolset_opens_the_accounts_credentials(tmp_path):
    for tool in (await kit.tools(kit.app(tmp_path, toolsets="all"))).values():
        path = tool.description.split("\n")[0].split(" ")[1]
        assert not path.startswith(("/api/token/", "/api/oauth/callback/", "/api/profile/generate_auth_token/",
                                    "/api/profile/totp/", "/api/profile/disconnect_social_account/",
                                    "/api/documents/bulk_download/")), tool.name


async def test_the_bundled_spec_is_the_fallback(tmp_path, capsys):
    assert "documents_list" in await kit.tools(kit.app(tmp_path, spec=kit.spec_web(404)))
    assert "bundled" in capsys.readouterr().err
