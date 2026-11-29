import json

import httpx
import pytest
from sesamcp.signin import LoginRejected

from tests import kit

EMPTY = {"username": "", "password": "", "code": "", "token": ""}
TOKEN = httpx.Response(200, json={"token": "t1"})


async def login(answer, **form):
    seen = []
    grant = await kit.hooks(lambda r: (seen.append(r), answer)[1]).check_login({**EMPTY, **form})
    return grant, seen


@pytest.mark.parametrize("code", ["", " 123456 "])
async def test_username_and_password_become_the_persons_token(code):
    grant, (request,) = await login(TOKEN, username=" me ", password=" p w ", code=code)
    assert grant == {"token": "t1"} and request.url.path == "/api/token/"
    assert json.loads(request.content) == {"username": "me", "password": " p w ", **({"code": "123456"} if code else {})}


async def test_a_pasted_token_is_checked_and_kept():
    grant, (request,) = await login(httpx.Response(200, json={}), token=" t2\n")
    assert grant == {"token": "t2"} and request.method == "GET"
    assert request.url.path == "/api/profile/" and request.headers["authorization"] == "Token t2"


@pytest.mark.parametrize("answer,form,said", [
    (httpx.Response(400, json={"non_field_errors": ["MFA code is required"]}), {"username": "a", "password": "b"}, "^Paperless-ngx: MFA code is required$"),
    (httpx.Response(429, json={"detail": "Expected available in 12 seconds."}), {"username": "a", "password": "b"}, "12 seconds"),
    (httpx.Response(500, text="<html>"), {"username": "a", "password": "b"}, "HTTP 500"),
    (httpx.Response(401, json={"detail": "x"}), {"token": "t"}, "does not accept this API token"),
    (TOKEN, {}, "Fill in either API token"), (TOKEN, {"username": "a"}, "Paperless password"),
    (TOKEN, {"username": "a", "password": "b", "token": "t"}, "Fill in either")])
async def test_a_refusal_is_explained(answer, form, said):
    with pytest.raises(LoginRejected, match=said):
        await login(answer, **form)


def test_disconnecting_never_touches_the_one_token():
    assert kit.hooks(lambda r: TOKEN).on_revoke is None


def test_the_page_folds_the_token_away():
    assert [bool(f.group) for f in kit.service().fields] == [False, False, False, True]
