import io
import json
import shutil
import subprocess
import urllib.error
from pathlib import Path

import pytest

import qca_api as api

ROOT = Path(__file__).resolve().parent.parent
READ_PATH = "/api/v1/forward/sessions/sess_test/events?limit=100&order=asc"
READER = {"VETO_REVIEWER_EVENTS_URL": "https://reader.test.workers.dev",
          "VETO_REVIEWER_EVENTS_KEY": "reader_test_" + "x" * 40}


def test_gateway_read_only_scope_and_original_content():
    node = shutil.which("node")
    if not node or not (ROOT / "node_modules/typescript").is_dir():
        pytest.skip("Node and local TypeScript are required")
    script = r'''
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('typescript');
const Module = require('node:module');
const {timingSafeEqual} = require('node:crypto');
crypto.subtle.timingSafeEqual = (a, b) => timingSafeEqual(Buffer.from(a), Buffer.from(b));
const filename = 'workers/reviewer-events/src/index.ts';
const m = new Module(filename, module);
m._compile(ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
  compilerOptions: {module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022},
}).outputText, filename);
const worker = m.exports.default;
const env = {READER_AUTH_TOKEN: 'reader_' + 'x'.repeat(40), QODER_PAT: 'upstream_private_test',
  VETO_IDENTITY_ID: 'idn_test', VETO_TEMPLATE_ID: 'tmpl_test', VETO_SCHEDULE_ID: 'sched_test',
  READER_EXPIRES_AT: new Date(Date.now() + 600000).toISOString()};
const session = {id: 'sess_test', identity_id: 'idn_test', template: {id: 'tmpl_test'},
  metadata: {schedule_id: 'sched_test'}};
const native = {id: 'evt_original', session_id: 'sess_test', type: 'agent.thread_message_received',
  from_template_name: 'veto-red-team', from_session_thread_id: 'sthr_test',
  processed_at: '2026-11-24T14:51:36.993097Z',
  content: [{type: 'text', text: 'malformed original\n [{"id":"BMY","verdict":"KEEP"}]'}],
  private_debug: 'not exposed'};
let currentSession, page, calls, failure;
function reset() {
  currentSession = structuredClone(session);
  page = {data: [native], has_more: false}; calls = []; failure = null;
}
global.fetch = async (url, options) => {
  calls.push({url, options});
  assert.equal(options.method, 'GET'); assert.equal(options.redirect, 'error');
  assert.equal(options.headers.Authorization, 'Bearer ' + env.QODER_PAT);
  assert.ok(options.signal instanceof AbortSignal);
  assert.ok(url.startsWith('https://api.qoder.com/api/v1/forward/sessions/sess_test'));
  if (failure) return failure();
  return Response.json(url.includes('/events?') ? page : currentSession);
};
const endpoint = 'https://gateway.test/api/v1/forward/sessions/sess_test/events?limit=100&order=asc';
async function read({url = endpoint, method = 'GET', token = env.READER_AUTH_TOKEN, bindings = env} = {}) {
  return worker.fetch(new Request(url, {method, headers: token === null ? {} : {Authorization: 'Bearer ' + token}}), bindings);
}
(async () => {
  reset();
  page.data.push({id: 'evt_coordinator', type: 'agent.thread_message_received', session_id: 'sess_test',
    from_template_name: 'veto-desk-chief', content: 'must not escape'},
    {...native, id: 'evt_other', session_id: 'sess_other'});
  let response = await read();
  assert.equal(response.status, 200); assert.equal(response.headers.get('cache-control'), 'no-store');
  let body = await response.json();
  assert.equal(body.data.length, 1); assert.deepEqual(body.data[0].content, native.content);
  assert.equal(body.data[0].processed_at, native.processed_at);
  assert.equal(body.data[0].from_session_thread_id, native.from_session_thread_id);
  assert.ok(!('private_debug' in body.data[0])); assert.equal(body.next_after_id, 'evt_other');
  assert.equal(calls.length, 2);
  reset(); page = {data: [{id: 'evt_filtered', type: 'runtime.other'}], has_more: true};
  body = await (await read()).json();
  assert.deepEqual(body, {data: [], has_more: true, next_after_id: 'evt_filtered'});
  reset(); await read({url: endpoint + '&after_id=evt_filtered'});
  assert.ok(calls[1].url.endsWith('&after_id=evt_filtered'));
  for (const method of ['POST', 'PUT', 'DELETE', 'PATCH', 'HEAD', 'OPTIONS']) {
    reset(); assert.equal((await read({method})).status, 405); assert.equal(calls.length, 0);
  }
  for (const path of ['/send', '/api/v1/forward/templates', '/api/v1/forward/sessions/sess_test',
    '/api/v1/forward/sessions/sess_test/events/evt_original', '/api/v1/broker/orders',
    '/api/v1/forward/sessions/sess_test%2fother/events']) {
    reset(); assert.equal((await read({url: 'https://gateway.test' + path})).status, 404);
    assert.equal(calls.length, 0);
  }
  for (const query of ['', '?limit=1&order=asc', '?limit=100&order=desc', '?limit=100&order=asc&url=https://evil.test',
    '?limit=100&order=asc&after_id=evt_bad/path', '?limit=100&order=asc&limit=100']) {
    reset(); assert.equal((await read({url: endpoint.split('?')[0] + query})).status, 400);
    assert.equal(calls.length, 0);
  }
  for (const token of [null, 'wrong', env.READER_AUTH_TOKEN + ' invalid']) {
    reset(); assert.equal((await read({token})).status, 401); assert.equal(calls.length, 0);
  }
  for (const patch of [{QODER_PAT: ''}, {READER_AUTH_TOKEN: ''}, {VETO_IDENTITY_ID: ''},
    {READER_EXPIRES_AT: 'invalid'}, {READER_EXPIRES_AT: '2000-01-01T00:00:00Z'}]) {
    reset(); assert.equal((await read({bindings: {...env, ...patch}})).status, 503);
    assert.equal(calls.length, 0);
  }
  for (const patch of [{id: 'sess_other'}, {identity_id: 'idn_other'}, {template: {id: 'tmpl_other'}},
    {template_id: 'tmpl_test', template: undefined}, {metadata: {schedule_id: 'sched_other'}}, {metadata: null}]) {
    reset(); Object.assign(currentSession, patch);
    assert.equal((await read()).status, 403); assert.equal(calls.length, 1);
  }
  for (const malformed of [{data: [], has_more: true}, {data: [null], has_more: false},
    {data: [{id: '../evil'}], has_more: false}, {data: {}, has_more: false}, {data: [], has_more: 'true'}]) {
    reset(); page = malformed; assert.equal((await read()).status, 502);
  }
  for (const create of [() => new Response('secret rejection', {status: 401}),
    () => new Response('not JSON'), () => new Response('x'.repeat(4 * 1024 * 1024 + 1)),
    () => new Response(new Uint8Array([0xff]))]) {
    reset(); failure = create; response = await read(); assert.equal(response.status, 502);
    assert.deepEqual(await response.json(), {error: 'reviewer_feed_unavailable'});
  }
  reset(); failure = () => {throw new Error('upstream_private_test');};
  response = await read(); assert.equal(response.status, 502);
  assert.ok(!(await response.text()).includes(env.QODER_PAT));
})().catch(error => {console.error(error); process.exitCode = 1;});
'''
    result = subprocess.run([node, "-e", script], cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


@pytest.fixture
def reader_env(monkeypatch):
    for key, value in READER.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(api, "pat", lambda: pytest.fail("event reads must never use account PAT"))


class ReaderResponse(io.BytesIO):
    status = 200


def test_reader_only_uses_restricted_key_and_preserves_content(reader_env, monkeypatch):
    content = {"data": [{"id": "evt_test", "content": [{"type": "text", "text": "original\nunchanged"}]}],
               "has_more": False}

    class Opener:
        def open(self, request, timeout):
            assert request.method == "GET"
            assert request.full_url == READER[api.REVIEWER_ENV_KEYS[0]] + READ_PATH
            assert request.get_header("Authorization") == "Bearer " + READER[api.REVIEWER_ENV_KEYS[1]]
            assert timeout == 15
            return ReaderResponse(json.dumps(content).encode())

    def build(handler):
        assert isinstance(handler, api._NoRedirect)
        return Opener()

    monkeypatch.setattr(api.urllib.request, "build_opener", build)
    assert api.read_reviewer_events(READ_PATH) == (200, content)
    assert api._NoRedirect().redirect_request(None, None, 302, "", {}, "https://evil.test") is None


@pytest.mark.parametrize("path", ["/api/v1/forward/templates", READ_PATH + "&url=other", READ_PATH + "&after_id=evt_bad/path"])
def test_reader_rejects_non_event_access(reader_env, monkeypatch, path):
    monkeypatch.setattr(api.urllib.request, "build_opener", lambda *a: pytest.fail("must reject before network"))
    with pytest.raises(ValueError, match="invalid reviewer-event read path"):
        api.read_reviewer_events(path)


@pytest.mark.parametrize("raw", [b"not JSON", b"\xff", b"x" * (4 * 1024 * 1024 + 1)])
def test_reader_rejects_malformed_or_oversized_response(reader_env, monkeypatch, raw):
    class Opener:
        def open(self, request, timeout):
            return ReaderResponse(raw)
    monkeypatch.setattr(api.urllib.request, "build_opener", lambda *a: Opener())
    with pytest.raises(ValueError, match="HOLD"):
        api.read_reviewer_events(READ_PATH)


def test_reader_has_no_account_or_local_secret_fallback(monkeypatch, tmp_path):
    for key in api.REVIEWER_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    local = tmp_path / "reader.json"
    local.write_text(json.dumps(READER))
    local.chmod(0o600)
    monkeypatch.setattr(api, "REVIEWER_CONFIG", local)
    monkeypatch.setenv("QODER_PAT", "account_token_must_not_be_used")
    monkeypatch.setattr(api, "pat", lambda: pytest.fail("PAT fallback forbidden"))
    monkeypatch.setattr(api.urllib.request, "build_opener", lambda *a: pytest.fail("credentials missing"))
    with pytest.raises(SystemExit, match="restricted reviewer-event credentials missing"):
        api.read_reviewer_events(READ_PATH)
    assert api.reviewer_env() == READER
    local.chmod(0o644)
    with pytest.raises(SystemExit, match="must be private"):
        api.reviewer_env()


@pytest.mark.parametrize("url", ["http://reader.test.workers.dev", "https://reader.test.workers.dev/extra",
                                 "https://user:password@reader.test.workers.dev", "https://reader.test.workers.dev?x=1",
                                 "https://reader.test.workers.dev:443", "https://evil.test"])
def test_release_reader_config_rejects_unsafe_destinations(reader_env, monkeypatch, url):
    monkeypatch.setenv("VETO_REVIEWER_EVENTS_URL", url)
    with pytest.raises(SystemExit, match="invalid reviewer-event reader configuration"):
        api.reviewer_env()


def test_reader_http_errors_never_surface_upstream_content(reader_env, monkeypatch):
    class Opener:
        def open(self, request, timeout):
            raise urllib.error.HTTPError(request.full_url, 302, "redirect", {}, io.BytesIO(b"private error body"))
    monkeypatch.setattr(api.urllib.request, "build_opener", lambda *a: Opener())
    assert api.read_reviewer_events(READ_PATH) == (302, {})


def test_release_redacts_reader_key_and_pat():
    result = api.redact({"body": {"environment_variables": {**READER, "QODER_PAT": "upstream_private"}}})
    env = result["body"]["environment_variables"]
    assert env["VETO_REVIEWER_EVENTS_KEY"] == "<redacted>"
    assert env["QODER_PAT"] == "<redacted>"
    assert env["VETO_REVIEWER_EVENTS_URL"] == READER["VETO_REVIEWER_EVENTS_URL"]
