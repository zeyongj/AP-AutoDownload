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
        self.sleeps = []
        ctx.enter_context(patch.object(g, "_sleep", self.sleeps.append))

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
                         {"$select": ["id,receivedDateTime"], "$orderby": ["receivedDateTime desc"], "$top": ["2"]})
        self.assertTrue(reads[0].full_url.endswith("/A/$value"))
        for secret in ["test-secret", "fake-code", "abc@example.invalid", "Hello"]:
            self.assertNotIn(secret, str(self.messages))

    def test_fifty_newest_and_safe_id_encoding(self):
        ids = ["i+/="] + [str(i) for i in range(1, 52)]
        self.open.side_effect = [login(), rows(*ids)] + [Response(MIME) for _ in range(50)]
        self.assertEqual(self.get(limit=50), [(key, MIME) for key in ids[:50]])
        listing = self.open.call_args_list[1].args[0]
        self.assertEqual(parse_qs(urlsplit(listing.full_url).query),
                         {"$select": ["id,receivedDateTime"], "$orderby": ["receivedDateTime desc"], "$top": ["50"]})
        self.assertEqual(self.open.call_args_list[2].args[0].full_url, g._GRAPH +
                         "/v1.0/me/messages/i%2B%2F%3D/$value")

    def test_folder_and_date_arguments_removed(self):
        for arg in ("folder", "after", "before"):
            with self.subTest(arg=arg), self.assertRaises(TypeError):
                self.get(**{arg: "bad"})
        self.begin.assert_not_called()
        self.open.assert_not_called()

    def test_bad_scope_stops_before_mail_access(self):
        for scopes in ["Mail.ReadWrite", "Mail.Read Mail.Send", "Mail.Read.Shared", "Mail.Read Mail.ReadWrite.Shared",
                       "Mail.Read Mail.Read.Shared Mail.Send", ""]:
            with self.subTest(scopes=scopes):
                self.open.reset_mock()
                self.open.side_effect = [login(scopes)]
                with self.assertRaises(g.GraphError):
                    self.get()
                self.assertEqual(self.open.call_count, 1)

    def test_reject_invalid_inputs_before_login(self):
        for args in [dict(limit=51), dict(limit=0), dict(limit=True), dict(limit=1.5),
                     dict(mailbox="AP@example.com"), dict(mailbox=" "), dict(mailbox=None),
                     dict(mailbox="evil/../other"), dict(mailbox="ap@example"), dict(mailbox="ap@example.com/x"),
                     dict(mailbox="ap+x@example.com"), dict(mailbox="ap@example.com?x=1")]:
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
        query = "?$select=id%2CreceivedDateTime&$orderby=receivedDateTime%20desc&$top=50"
        for invalid in (g._GRAPH + "/v1.0/users/test/mailFolders/inbox/messages",
                        g._GRAPH + "/v1.0/me/mailFolders/archive/messages",
                        g._GRAPH + "/v1.0/me/mailFolders/inbox", base + "/childFolders",
                        g._GRAPH + "/v1.0/me/mailFolders/recoverableitemsdeletions/messages",
                        g._GRAPH + "/v1.0/users/ap@example.com/mailFolders/sentitems/messages",
                        g._GRAPH + "/v1.0/users/../me/mailFolders/inbox/messages",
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
                         {"$select": ["id,receivedDateTime"], "$orderby": ["receivedDateTime desc"], "$top": ["3"],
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
        listed, outcomes, retries = [], [], []
        busy = lambda: HTTPError("https://x", 503, "busy", {"Retry-After": "7"}, BytesIO())
        self.open.side_effect = [login(), rows("big", "ok", "late"), Response(b"x", {"Content-Length": "200"}),
                                 Response(MIME), busy(), busy(), busy(), busy()]
        with patch.object(g, "MAX_MIME", 100):
            got = self.get(on_listed=lambda ids, info: listed.extend(ids),
                           on_skip=lambda mid, why, outcome: outcomes.append((mid, outcome)),
                           on_retry=lambda *a: retries.append(a[:2]))
        self.assertEqual(got, [("ok", MIME)])
        self.assertEqual(listed, ["big", "ok", "late"])
        self.assertEqual(outcomes, [("big", "skipped"), ("late", "failed")])
        self.assertEqual(retries, [(1, 7), (2, 7), (3, 7)])  # Retry-After honoured, 3 retries
        self.assertEqual(self.sleeps, [7, 7, 7])

    def test_transient_errors_are_retried_then_succeed(self):
        def flaky(errors):
            calls = iter([login(), *errors, rows("A"), Response(MIME)])
            def opener(*a, **k):
                item = next(calls)
                if isinstance(item, Exception):
                    raise item
                return item
            return opener
        for errors, waits in (([HTTPError("https://x", 429, "slow", {}, BytesIO())], [2]),
                              ([OSError("reset"), OSError("reset")], [2, 4])):
            self.sleeps.clear()
            self.open.side_effect = flaky(errors)
            self.assertEqual(self.get(), [("A", MIME)])
            self.assertEqual(self.sleeps, waits)

    def test_since_pages_through_everything_and_reports_cap(self):
        base = g._GRAPH + "/v1.0/me/mailFolders/inbox/messages"
        since = "2026-12-14T23:10:00Z"
        page = lambda ids, nxt=None: Response(dict(
            value=[{"id": x, "receivedDateTime": "2026-12-15T00:0%d:00.123Z" % (i % 10)} for i, x in enumerate(ids)],
            **({"@odata.nextLink": nxt} if nxt else {})))
        nxt = base + "?" + "&".join(["%24select=id%2CreceivedDateTime", "%24orderby=receivedDateTime+asc",
                                     "%24top=50", "%24filter=receivedDateTime+ge+" + since, "%24skip=50"])
        first = ["p%d" % i for i in range(50)]
        second = ["q%d" % i for i in range(30)]
        info = {}
        self.open.side_effect = [login(), page(first, nxt), page(second)] + [Response(MIME) for _ in range(80)]
        got = self.get(since=since, on_listed=lambda ids, i: info.update(i, n=len(ids)))
        self.assertEqual(len(got), 80)  # more than 50: nothing after the first page is dropped
        self.assertEqual(info, {"complete": True, "newest": "2026-12-15T00:09:00Z", "folders": 1, "n": 80})
        listing = parse_qs(urlsplit(self.open.call_args_list[1].args[0].full_url).query)
        self.assertEqual(listing["$filter"], ["receivedDateTime ge " + since])
        self.assertEqual(listing["$orderby"], ["receivedDateTime asc"])  # oldest first
        self.open.side_effect = [login(), page(first, nxt), page(second)] + [Response(MIME) for _ in range(60)]
        self.get(since=since, cap=60, on_listed=lambda ids, i: info.update(i, n=len(ids)))
        self.assertEqual((info["complete"], info["n"]), (False, 60))  # cap reached is reported
        for bad in ("2026-12-14", "x' or 1 eq 1"):
            with self.assertRaises(g.GraphError):
                self.get(since=bad)
        self.assertFalse(g._filter_ok("receivedDateTime ge 2026-12-14T23:10:00Z", "2026-12-14T23:11:00Z"))

    def renewing(self, **extra):
        body = {"access_token": "first-access", "token_type": "Bearer", "scope": "Mail.Read offline_access",
                "expires_in": 3600, "refresh_token": "first-refresh"}
        body.update(extra)
        return Response(body)

    def test_same_second_overlap_does_not_starve_later_ids(self):
        stamp = "2026-12-15T00:00:00Z"
        known, rounds = {}, []
        for _ in range(2):
            page = Response({"value": [{"id": x, "receivedDateTime": stamp} for x in "ABC"]})
            self.open.side_effect = [login(), page, Response(MIME), Response(MIME)]
            got = self.get(since=stamp, cap=2,
                           attempted=lambda ids: {x: known[x] for x in ids if x in known},
                           already=known.__contains__,
                           on_listed=lambda ids, info: rounds.append(info["complete"]))
            known.update({mid: "imported" for mid, _ in got})
        self.assertEqual(rounds, [False, True])
        self.assertEqual(got, [("C", MIME)])
        self.assertEqual(set(known), set("ABC"))

    def test_pages_past_a_full_previously_attempted_page(self):
        stamp = "2026-12-15T00:00:00Z"
        first = ["m%d" % i for i in range(50)]
        nxt = g._GRAPH + "/v1.0/me/mailFolders/inbox/messages?" + (
            "%24select=id%2CreceivedDateTime&%24orderby=receivedDateTime+asc&%24top=50"
            "&%24filter=receivedDateTime+ge+" + stamp + "&%24skip=50")
        page = {"value": [{"id": x, "receivedDateTime": stamp} for x in first], "@odata.nextLink": nxt}
        self.open.side_effect = [login(), Response(page), Response({"value": [
            {"id": "new", "receivedDateTime": stamp}]}), Response(MIME)]
        info = {}
        got = self.get(since=stamp, cap=1, attempted=lambda ids: {x: "failed" for x in ids if x in first},
                       on_listed=lambda ids, i: info.update(i))
        self.assertEqual(got, [("new", MIME)])
        self.assertTrue(info["complete"])
        self.assertEqual(info["deferred"], 50)

    def test_retry_pressure_does_not_displace_new_mail_in_another_folder(self):
        stamp, later = "2026-12-15T00:00:00Z", "2026-12-15T00:01:00Z"
        self.open.side_effect = [login(), Response({"value": [
            {"id": "AAMkFolder1aaaaaaaaaaaaaaa", "childFolderCount": 0}]}),
            Response({"value": [{"id": x, "receivedDateTime": stamp} for x in "ABCDE"]}),
            Response({"value": [{"id": "F", "receivedDateTime": later}]}), Response(MIME), Response(MIME)]
        prior = dict(A="imported", B="failed", C="skipped", D="failed", E="skipped")
        info = {}
        got = self.get(since=stamp, cap=2, subfolders=True,
                       attempted=lambda ids: {x: prior[x] for x in ids if x in prior},
                       on_listed=lambda ids, i: info.update(i))
        self.assertEqual(got, [("B", MIME), ("F", MIME)])
        self.assertEqual((info["complete"], info["deferred"], info["newest"]), (True, 3, later))

    def test_timed_session_renews_in_memory_before_expiry(self):
        now = [1000.0]
        self.open.side_effect = [self.renewing()]
        session = g.Session(TENANT, CLIENT, self.messages.append, renew=True, clock=lambda: now[0])
        first = parse_qs(self.open.call_args.args[0].data.decode())
        self.assertEqual(first["scope"], [g._GRAPH + "/Mail.Read offline_access"])
        self.assertEqual(session.token(), "first-access")
        self.assertEqual(self.open.call_count, 1)
        now[0] += 3600 - 200  # inside the 5-minute margin
        self.open.side_effect = [Response({"access_token": "second-access", "token_type": "Bearer",
                                           "scope": "Mail.Read", "expires_in": 3600,
                                           "refresh_token": "second-refresh"})]
        self.assertEqual(session.token(), "second-access")
        renew = self.open.call_args.args[0]
        self.assertEqual(renew.get_method(), "POST")
        self.assertEqual(urlsplit(renew.full_url).path, "/" + TENANT + "/oauth2/v2.0/token")
        form = parse_qs(renew.data.decode())
        self.assertEqual(form["grant_type"], ["refresh_token"])
        self.assertEqual(form["refresh_token"], ["first-refresh"])
        self.assertNotIn("client_secret", form)
        self.assertEqual(session._refresh, "second-refresh")  # the newest one only
        self.assertEqual(self.begin.call_count, 1)  # no second browser sign-in
        for secret in ["first-refresh", "second-refresh", "first-access", "second-access"]:
            self.assertNotIn(secret, str(self.messages))
        session.close()
        self.assertIsNone(session._refresh)
        self.assertIsNone(session._access)

    def test_timed_session_needs_offline_access(self):
        self.open.side_effect = [login("Mail.Read")]
        with self.assertRaisesRegex(g.GraphError, "offline_access"):
            g.Session(TENANT, CLIENT, self.messages.append, renew=True)

    def test_manual_sign_in_never_asks_for_or_keeps_renewal(self):
        now = [0.0]
        self.open.side_effect = [Response({"access_token": "a", "token_type": "Bearer", "scope": "Mail.Read",
                                           "expires_in": 3600, "refresh_token": "unexpected"})]
        session = g.Session(TENANT, CLIENT, self.messages.append, clock=lambda: now[0])
        self.assertEqual(parse_qs(self.open.call_args.args[0].data.decode())["scope"], [g._GRAPH + "/Mail.Read"])
        self.assertFalse(session.renewable)
        now[0] = 3600
        with self.assertRaises(g.SignInNeeded):
            session.token()
        self.open.side_effect = [login("Mail.Read offline_access")]
        with self.assertRaisesRegex(g.GraphError, "超出"):
            g.Session(TENANT, CLIENT, self.messages.append)

    def test_rejected_renewal_pauses_but_network_trouble_keeps_sign_in(self):
        now = [0.0]
        self.open.side_effect = [self.renewing()]
        session = g.Session(TENANT, CLIENT, self.messages.append, renew=True, clock=lambda: now[0])
        now[0] = 3500
        self.open.side_effect = [OSError("offline")]
        with self.assertRaises(g.GraphError) as caught:
            session.token()
        self.assertNotIsInstance(caught.exception, g.SignInNeeded)
        self.assertTrue(session.renewable)
        self.open.side_effect = [HTTPError("u", 400, "invalid_grant", {}, BytesIO(b"{}"))]
        with self.assertRaises(g.SignInNeeded):
            session.token()
        self.assertFalse(session.renewable)

    def test_known_mail_is_not_downloaded_again(self):
        self.open.side_effect = [login(), rows("A", "B"), Response(MIME)]
        self.assertEqual(self.get(already=lambda mid: mid == "A"), [("B", MIME)])
        reads = [c.args[0].full_url for c in self.open.call_args_list[2:]]
        self.assertEqual(len(reads), 1)
        self.assertTrue(reads[0].endswith("/B/$value"))

    def test_fetch_reuses_a_signed_in_session(self):
        self.open.side_effect = [self.renewing()]
        session = g.Session(TENANT, CLIENT, self.messages.append, renew=True)
        self.open.side_effect = [rows("A"), Response(MIME)]
        got = list(g.fetch("", "", "", 3, self.messages.append, session=session))
        self.assertEqual(got, [("A", MIME)])
        self.assertEqual(self.begin.call_count, 1)
        for req in [c.args[0] for c in self.open.call_args_list[1:]]:
            self.assertEqual(req.get_header("Authorization"), "Bearer first-access")

    def test_read_status_never_affects_selection_and_nothing_is_changed(self):
        since = "2026-12-14T23:10:00Z"
        mixed = Response({"value": [
            {"id": "opened", "receivedDateTime": "2026-12-15T00:01:00Z", "isRead": True},
            {"id": "unopened", "receivedDateTime": "2026-12-15T00:02:00Z", "isRead": False}]})
        self.open.side_effect = [login(), mixed, Response(MIME), Response(MIME)]
        self.assertEqual([m for m, _ in self.get(since=since)], ["opened", "unopened"])
        requests = [c.args[0] for c in self.open.call_args_list[1:]]
        self.assertTrue(all(r.get_method() == "GET" for r in requests))  # never marks read or moves mail
        self.assertTrue(all("isread" not in r.full_url.casefold() for r in requests))
        base = "$select=id%2CreceivedDateTime&$orderby=receivedDateTime%20asc&$top=50&$filter="
        for bad in ("isRead%20eq%20false", "receivedDateTime%20ge%20" + since + "%20and%20isRead%20eq%20false"):
            self.assertIsNone(g._page_params(base + bad))
        self.assertEqual(g.CAP, 1000)
    def test_both_read_only_mail_permissions_are_accepted(self):
        self.open.side_effect = [login("Mail.Read Mail.Read.Shared"), rows("A"), Response(MIME)]
        self.assertEqual(self.get(), [("A", MIME)])

    def test_shared_mailbox_reads_only_that_mailbox_with_shared_permission(self):
        box = "ap@example.com"
        self.open.side_effect = [login("Mail.Read.Shared"), rows("A"), Response(MIME)]
        self.assertEqual(self.get(mailbox=box), [("A", MIME)])
        token, listing, read = [c.args[0] for c in self.open.call_args_list]
        self.assertEqual(parse_qs(token.data.decode())["scope"], [g._GRAPH + "/Mail.Read.Shared"])
        self.assertEqual(urlsplit(listing.full_url).path, "/v1.0/users/ap@example.com/mailFolders/inbox/messages")
        self.assertEqual(read.full_url, g._GRAPH + "/v1.0/users/ap@example.com/messages/A/$value")
        self.assertTrue(all(c.args[0].get_method() == "GET" for c in self.open.call_args_list[1:]))
        self.open.side_effect = [login("Mail.Read")]
        with self.assertRaises(g.GraphError):  # personal permission only: no shared read
            self.get(mailbox=box)
        self.assertEqual(g.check_mailbox(" AP@Example.com "), box)
        self.assertEqual(g.check_mailbox(""), "")

    def test_shared_mailbox_permission_error_names_the_fix_not_the_address(self):
        denied = lambda *a, **k: (_ for _ in ()).throw(HTTPError("https://x", 403, "no", {}, BytesIO()))
        calls = iter([login("Mail.Read.Shared")])
        self.open.side_effect = lambda *a, **k: next(calls, None) or denied()
        with self.assertRaises(g.GraphError) as caught:
            self.get(mailbox="ap@example.com")
        self.assertIn("Mail.Read.Shared", str(caught.exception))
        self.assertNotIn("ap@example.com", str(caught.exception))

    def test_session_must_match_the_mailbox(self):
        self.open.side_effect = [self.renewing()]
        session = g.Session(TENANT, CLIENT, self.messages.append, renew=True)
        with self.assertRaisesRegex(g.GraphError, "重新登录"):
            list(g.fetch("", "", "ap@example.com", 3, self.messages.append, session=session))

    def test_subfolders_are_found_and_merged_by_time(self):
        f1, f2, f3 = "AAMkFolder1aaaaaaaaaaaaaaa", "AAMkFolder2bbbbbbbbbbbbbbb", "AAMkFolder3ccccccccccccccc"
        since = "2026-12-14T23:00:00Z"
        folders = lambda *items: Response({"value": [{"id": f, "childFolderCount": n} for f, n in items]})
        dated = lambda *items: Response({"value": [{"id": m, "receivedDateTime": t} for m, t in items]})
        self.open.side_effect = [
            login(), folders((f1, 1), (f2, 0)), folders((f3, 0)),
            dated(("in1", "2026-12-15T00:03:00Z"), ("in2", "2026-12-15T00:06:00Z")),
            dated(("a1", "2026-12-15T00:01:00Z")), dated(("b1", "2026-12-15T00:05:00Z"), ("in1", "2026-12-15T00:03:00Z")),
            dated(("c1", "2026-12-15T00:02:00Z")),
        ] + [Response(MIME) for _ in range(5)]
        info = {}
        got = self.get(since=since, subfolders=True, on_listed=lambda ids, i: info.update(i, ids=ids))
        self.assertEqual(info["ids"], ["a1", "c1", "in1", "b1", "in2"])  # one list, oldest first, no duplicate
        self.assertEqual((info["folders"], info["complete"], info["newest"]), (4, True, "2026-12-15T00:06:00Z"))
        self.assertEqual(len(got), 5)
        paths = [urlsplit(c.args[0].full_url).path for c in self.open.call_args_list[1:7]]
        self.assertEqual(paths, ["/v1.0/me/mailFolders/inbox/childFolders", f"/v1.0/me/mailFolders/{f1}/childFolders",
                                 "/v1.0/me/mailFolders/inbox/messages", f"/v1.0/me/mailFolders/{f1}/messages",
                                 f"/v1.0/me/mailFolders/{f2}/messages", f"/v1.0/me/mailFolders/{f3}/messages"])
        # Over the cap: the earliest ones across all folders are kept, the rest is reported, not dropped silently.
        self.open.side_effect = [
            login(), folders((f1, 0)),
            dated(("in1", "2026-12-15T00:03:00Z"), ("in2", "2026-12-15T00:06:00Z")),
            dated(("a1", "2026-12-15T00:01:00Z"), ("a2", "2026-12-15T00:04:00Z")),
        ] + [Response(MIME) for _ in range(3)]
        self.get(since=since, subfolders=True, cap=3, on_listed=lambda ids, i: info.update(i, ids=ids))
        self.assertEqual((info["ids"], info["complete"], info["newest"]),
                         (["a1", "in1", "a2"], False, "2026-12-15T00:04:00Z"))

    def test_too_many_subfolders_stop_the_read(self):
        page = lambda n: Response({"value": [{"id": "AAMkFolder%03d%03daaaaaaaaa" % (n, i), "childFolderCount": 0}
                                             for i in range(50)], "@odata.nextLink": g._GRAPH +
                                   "/v1.0/me/mailFolders/inbox/childFolders?$select=id%2CchildFolderCount"
                                   "&$top=50&$skip=" + str(50 * (n + 1))})
        self.open.side_effect = [login()] + [page(n) for n in range(4)]
        with patch.object(g, "_MAX_FOLDERS", 120), self.assertRaisesRegex(g.GraphError, "子文件夹超过"):
            self.get(subfolders=True)

    def test_folder_listing_parameters_are_fixed(self):
        base = g._GRAPH + "/v1.0/me/mailFolders/inbox/childFolders"
        for query in ("", "?$select=id&$top=50", "?$select=id%2CchildFolderCount&$top=999",
                      "?$select=id%2CchildFolderCount&$top=50&$filter=x"):
            with self.subTest(query=query), self.assertRaises(g.GraphError):
                g._read(Request(base + query), 100)
        self.open.assert_not_called()

    def test_no_server_secrets_in_errors(self):
        for code in [302, 403, 429, 503]:
            fail = lambda *a, **k: (_ for _ in ()).throw(
                HTTPError("https://sensitive", code, "test-secret", {}, BytesIO()))
            calls = iter([login()])
            self.open.side_effect = lambda *a, **k: next(calls, None) or fail()
            with self.assertRaises(g.GraphError) as caught:
                self.get()
            self.assertNotIn("test-secret", str(caught.exception))
            self.assertNotIn("sensitive", str(caught.exception))

    def test_truncated_response_rejected(self):
        outcomes = []
        self.open.side_effect = [login(), rows("A")] + [Response(b"small", {"Content-Length": "30"})] * 4
        self.assertEqual(self.get(on_skip=lambda mid, why, outcome: outcomes.append(outcome)), [])
        self.assertEqual(outcomes, ["failed"])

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
            body = dummy.wfile.write.call_args.args[0]
            self.assertNotIn(b"code=", body)
            self.assertTrue(body.splitlines()[0].isascii())


if __name__ == "__main__":
    main()
