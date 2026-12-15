"""离线测试。没有浏览器启动、套接字监听或实际网络请求。"""
import base64
from contextlib import ExitStack
import hashlib
from io import BytesIO
import json
from unittest import TestCase, main
from unittest.mock import patch, Mock
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request

import graph_reader as g

TENANT = "12345678-1111-2222-3333-0123456789ab"
CLIENT = "11111111-2222-3333-4444-555555555555"
MIME = b"From: abc@example.invalid\r\nSubject: Mail\r\n\r\nHello"


class Response(BytesIO):
    status = 200

    def __init__(self, body, headers=None):
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        super().__init__(body)
        self.headers = {"Content-Length": str(len(body))} if headers is None else headers


def login(scope="Mail.Read"):
    return Response({"access_token": "test-secret", "token_type": "Bearer", "scope": scope})


def rows(*ids):
    return Response({"value": [{"id": item} for item in ids]})


class GraphReaderTest(TestCase):
    def setUp(self):
        ctx = ExitStack()
        self.addCleanup(ctx.close)
        self.begin = ctx.enter_context(patch.object(g, "_begin_login", return_value=(
            "http://localhost:33495", "fake-code")))
        self.open = ctx.enter_context(patch.object(g, "build_opener")).return_value.open
        self.messages = []

    def get(self, mailbox="", limit=3, **kw):
        return list(g.fetch(TENANT, CLIENT, mailbox, limit, self.messages.append, **kw))

    def test_personal_reads_only_and_exact_limit(self):
        self.open.side_effect = [login(), rows("A", "A", "B", "C"), Response(MIME), Response(MIME)]
        self.assertEqual(self.get(limit=2), [("A", MIME), ("B", MIME)])
        token, listing, *reads = [c.args[0] for c in self.open.call_args_list]
        self.assertEqual(token.full_url, g._LOGIN + "/" + TENANT + "/oauth2/v2.0/token")
        self.assertEqual(token.get_method(), "POST")
        payload = parse_qs(token.data.decode())
        self.assertNotIn("client_secret", payload)
        self.assertEqual(payload["scope"], [g._GRAPH + "/Mail.Read"])
        digest = hashlib.sha256(payload["code_verifier"][0].encode()).digest()
        self.assertEqual(base64.urlsafe_b64encode(digest).rstrip(b"=").decode(),
                         self.begin.call_args.args[3])
        for req in [listing] + reads:
            self.assertEqual(req.get_method(), "GET")
            self.assertIsNone(req.data)
            self.assertEqual(req.get_header("Prefer"), 'IdType="ImmutableId"')
            self.assertEqual(req.get_header("Authorization"), "Bearer test-secret")
            self.assertEqual(urlsplit(req.full_url).netloc, "graph.microsoft.com")
        self.assertEqual(urlsplit(listing.full_url).path, "/v1.0/me/mailFolders/inbox/messages")
        self.assertEqual(parse_qs(urlsplit(listing.full_url).query),
                         {"$select": ["id"], "$orderby": ["receivedDateTime desc"], "$top": ["2"]})
        self.assertTrue(reads[0].full_url.endswith("/A/$value"))
        for secret in ["test-secret", "fake-code", "abc@example.invalid", "Hello"]:
            self.assertNotIn(secret, str(self.messages))

    def test_fifty_newest_and_safe_id_encoding(self):
        ids = ["i+/="] + [str(i) for i in range(1, 52)]
        self.open.side_effect = [login(), rows(*ids)] + [Response(MIME) for _ in range(50)]
        self.assertEqual(self.get(limit=50), [(key, MIME) for key in ids[:50]])
        listing = self.open.call_args_list[1].args[0]
        self.assertEqual(parse_qs(urlsplit(listing.full_url).query),
                         {"$select": ["id"], "$orderby": ["receivedDateTime desc"], "$top": ["50"]})
        self.assertEqual(self.open.call_args_list[2].args[0].full_url, g._GRAPH +
                         "/v1.0/me/mailFolders/inbox/messages/i%2B%2F%3D/$value")

    def test_folder_and_date_arguments_removed(self):
        for arg in ("folder", "after", "before"):
            with self.subTest(arg=arg), self.assertRaises(TypeError):
                self.get(**{arg: "bad"})
        self.begin.assert_not_called()
        self.open.assert_not_called()

    def test_bad_scope_stops_before_mail_access(self):
        for scopes in ["Mail.ReadWrite", "Mail.Read Mail.Send", "Mail.Read.Shared", "Mail.Read Mail.Read.Shared", ""]:
            with self.subTest(scopes=scopes):
                self.open.reset_mock()
                self.open.side_effect = [login(scopes)]
                with self.assertRaises(g.GraphError):
                    self.get()
                self.assertEqual(self.open.call_count, 1)

    def test_reject_invalid_inputs_before_login(self):
        for args in [dict(limit=51), dict(limit=0), dict(limit=True), dict(limit=1.5),
                     dict(mailbox="ap@example.invalid"), dict(mailbox=" "), dict(mailbox=None),
                     dict(mailbox="evil/../other")]:
            with self.subTest(args=args), self.assertRaises(g.GraphError):
                self.get(**args)
        with self.assertRaises(g.GraphError):
            list(g.fetch("bad/tenant", CLIENT, "", 2, self.messages.append))
        self.begin.assert_not_called()
        self.open.assert_not_called()

    def test_graph_rejects_mutation_and_foreign_urls(self):
        for url, method in [(g._GRAPH + "/v1.0/me/messages", "POST"),
                            (g._GRAPH + "/v1.0/me/messages", "DELETE"),
                            (g._GRAPH + "/v1.0/me/messages", "PATCH"),
                            (g._GRAPH + ".example.invalid/v1.0/me/messages", "GET"),
                            ("http://graph.microsoft.com/v1.0/me/messages", "GET"),
                            (g._LOGIN + "/bad/token", "POST")]:
            with self.subTest(method=method), self.assertRaises(g.GraphError):
                g._read(Request(url, method=method), 100)
        self.open.assert_not_called()
        self.assertIsNone(g._NoRedirect().redirect_request(None, None, 302, "", {}, "https://invalid/"))

    def test_only_inbox_listing_and_its_mime_may_be_requested(self):
        base = g._GRAPH + "/v1.0/me/mailFolders/inbox/messages"
        query = "?$select=id&$orderby=receivedDateTime%20desc&$top=50"
        for invalid in (g._GRAPH + "/v1.0/users/test/mailFolders/inbox/messages",
                        g._GRAPH + "/v1.0/me/mailFolders/archive/messages",
                        g._GRAPH + "/v1.0/me/messages", base + "/childFolders",
                        base + "/../messages", base + "/%2E%2E/messages"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(g.GraphError):
                    g._read(Request(invalid + query), 100)
                with self.assertRaises(g.GraphError):
                    g._read(Request(invalid + "/A/$value"), 100, mime=True)
        for suffix in ("", "/A", "/../$value", "/a/b/$value", "/A/$value?x=1",
                       "/a%2F..%2F/$value", "/A/attachments", "/A/%24value"):
            with self.subTest(suffix=suffix), self.assertRaises(g.GraphError):
                g._read(Request(base + suffix), 100, mime=True)
        for parameters in ("", query + "&$filter=a", query + "&$top=10",
                           query.replace("50", "51"), query.replace("desc", "asc")):
            with self.subTest(parameters=parameters), self.assertRaises(g.GraphError):
                g._read(Request(base + parameters), 100)
        for method in ("POST", "PATCH", "DELETE", "PUT"):
            with self.subTest(method=method), self.assertRaises(g.GraphError):
                g._read(Request(base + query, method=method), 100)
        self.open.assert_not_called()

    def test_paging_stays_in_same_folder(self):
        base = g._GRAPH + "/v1.0/me/mailFolders/inbox/messages"
        self.open.side_effect = [login(), Response({"value": [], "@odata.nextLink": base+"?$skip=1"}),
                                 rows("E"), Response(MIME)]
        self.assertEqual(self.get(), [("E", MIME)])
        self.assertEqual(parse_qs(urlsplit(self.open.call_args_list[2].args[0].full_url).query),
                         {"$select": ["id"], "$orderby": ["receivedDateTime desc"], "$top": ["3"],
                          "$skip": ["1"]})
        for target in ["https://example.invalid/irrelevant", g._GRAPH+"/v1.0/me/other",
                       base + "?$top=51&$skip=1", base + "?$filter=unwanted&$skip=1",
                       base + "?$select=body&$skip=1", base + "?$orderby=receivedDateTime%20asc&$skip=1"]:
            self.open.reset_mock()
            self.open.side_effect = [login(), Response({"value": [], "@odata.nextLink": target})]
            with self.assertRaises(g.GraphError):
                self.get()
            self.assertEqual(self.open.call_count, 2)

    def test_oversize_skip_continues_within_limit(self):
        for oversized in [Response(b"x", {"Content-Length": str(g.MAX_MIME + 1)}),
                          Response(b"x" * 101, {})]:
            with patch.object(g, "MAX_MIME", 100):
                self.open.side_effect = [login(), rows("big", "ok", "another"), oversized, Response(MIME)]
                self.assertEqual(self.get(limit=2), [("ok", MIME)])
                self.assertTrue(any("跳过" in x for x in self.messages))

    def test_whole_batch_is_listed_before_download_and_skips_reported(self):
        listed, skipped = [], []
        self.open.side_effect = [login(), rows("big", "ok", "late"), Response(b"x", {"Content-Length": "200"}),
                                 Response(MIME), HTTPError("https://x", 503, "busy", {}, BytesIO())]
        with patch.object(g, "MAX_MIME", 100), self.assertRaises(g.GraphError):
            self.get(on_listed=listed.extend, on_skip=lambda mid, why: skipped.append(mid))
        self.assertEqual(listed, ["big", "ok", "late"])  # "late" is known even though reading stopped
        self.assertEqual(skipped, ["big"])

    def test_no_server_secrets_in_errors(self):
        for code in [302, 403, 429, 503]:
            self.open.side_effect = [login(), HTTPError("https://sensitive", code, "test-secret", {}, BytesIO())]
            with self.assertRaises(g.GraphError) as caught:
                self.get()
            self.assertNotIn("test-secret", str(caught.exception))
            self.assertNotIn("sensitive", str(caught.exception))

    def test_truncated_response_rejected(self):
        self.open.side_effect = [login(), rows("A"), Response(b"small", {"Content-Length": "30"})]
        with self.assertRaises(g.GraphError):
            self.get()

    def test_callback_checks_host_state_and_unique_code(self):
        from email.message import Message
        for host, params, want in [
                ("evil:5123", "state=s&code=ok", {}),
                ("localhost:5123", "state=bad&code=ok", {}),
                ("localhost:5123", "state=s&state=s&code=ok", {}),
                ("localhost:5123", "state=s&code=abc&code=def", {}),
                ("localhost:5123", "state=s&error=denied", {"denied": True}),
                ("localhost:5123", "state=s&code=ok", {"code": "ok"})]:
            result = {}
            dummy = Mock()
            dummy.headers = Message()
            dummy.headers["Host"] = host
            dummy.server.server_port = 5123
            dummy.path = "/?" + params
            g._callback("s", result).do_GET(dummy)
            self.assertEqual(result, want)
            self.assertNotIn(b"code=", dummy.wfile.write.call_args.args[0])


if __name__ == "__main__":
    main()
