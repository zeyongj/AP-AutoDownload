"""只读 Microsoft Graph 邮件源。仅使用 Python 标准库，从不把令牌写入磁盘。

组织批准的单租户桌面应用需注册 http://localhost。读取本人邮箱用委托 Mail.Read，读取共享邮箱
用委托 Mail.Read.Shared（登录的账户还需对该共享邮箱有读取权限）。无密钥。共享邮箱地址只作为本机设置
保存在本机，不写入代码或仓库。手动读取不请求续期令牌。开着程序时定时读取（Session(renew=True)）额外请求 offline_access，
续期令牌只保存在本进程内存中，停止自动读取或退出程序即丢弃。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
from itertools import islice
import json
import re
import secrets
import time
from typing import Callable, Iterator
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import webbrowser
import i18n

_LOGIN = "https://login.microsoftonline.com"
_GRAPH = "https://graph.microsoft.com"
_MAX_JSON = 2 * 1024 * 1024
MAX_MIME = 32 * 1024 * 1024
_UUID = re.compile(r"[a-fA-F0-9]{8}-(?:[a-fA-F0-9]{4}-){3}[a-fA-F0-9]{12}")
_INBOX = "/v1.0/me/mailFolders/inbox/messages"  # 本人收件箱的邮件列表
# 邮箱地址只允许常见字符，避免拼出别的路径。共享邮箱示例：ap@example.com。
_MAILBOX = re.compile(r"[A-Za-z0-9._-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63})+")
_ROOT = r"/v1\.0/(?:me|users/" + _MAILBOX.pattern + r")"
# Graph 返回的文件夹标识经 quote(..., safe="") 编码后的样子：至少 20 个字符且含数字，
# 因此 archive、sentitems 等固定文件夹名称不会被接受。
_ENCODED_ID = r"(?:[A-Za-z0-9_-]|%2B|%2F)+(?:%3D){0,2}"
_FOLDER = (r"(?:inbox|(?=(?:[A-Za-z0-9_-]|%2B|%2F|%3D){20,})(?=[^/]*[0-9])" + _ENCODED_ID + r")")
_MAX_FOLDERS = 300  # 收件箱及其子文件夹的总数上限，超出时如实报告，不静默跳过
_MAX_DEPTH = 10
_FOLDER_SELECT = "id,childFolderCount"
_MESSAGE_ID = re.compile(r"[A-Za-z0-9_+/-]+={0,2}")
_MAX_MESSAGES = 50
_TIMEOUT = 45
_SELECT = "id,receivedDateTime"
_STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
CAP = 1000  # 单次“上次之后”读取的安全上限，超出时如实报告，不静默丢弃
_ATTEMPTS = 4  # 首次请求加 3 次自动重试
_RETRY_CODES = {429, 500, 502, 503, 504}
_MAX_WAIT = 120
_sleep = time.sleep


class GraphError(RuntimeError):
    """只含可展示给操作员的错误，不含请求、地址、邮件内容或服务器返回值。"""


class _Skip(GraphError):
    pass


class SignInNeeded(GraphError):
    """续期登录未通过（例如组织要求重新做 MFA）：需要操作员重新登录。"""


class _Transient(GraphError):
    """限流、服务暂不可用或网络中断：可以等待后重试。"""

    def __init__(self, text, wait=None):
        super().__init__(text)
        self.wait = wait


def _retry_after(headers):
    try:
        value = int(str((headers or {}).get("Retry-After", "")).strip())
    except (TypeError, ValueError, AttributeError):
        return None
    return min(max(value, 0), _MAX_WAIT)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _LocalCallback(HTTPServer):
    def handle_error(self, request, client_address):
        # HTTPServer 默认可能写出带敏感参数的异常信息。
        pass


def _callback(state, result):
    class Callback(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(2)
            super().setup()

        def log_message(self, *args):
            pass

        def do_GET(self):
            ok = False
            if (self.headers.get_all("Host") == [f"localhost:{self.server.server_port}"]
                    and self.path.startswith("/?") and len(self.path) < 16384):
                try:
                    args = parse_qs(self.path[2:], keep_blank_values=True, max_num_fields=20)
                    states = args.get("state", [])
                    if (len(states) == 1 and states[0].isascii()
                            and hmac.compare_digest(states[0], state)):
                        values = args.get("code", [])
                        if "error" in args:
                            result["denied"] = True
                        elif len(values) == 1 and values[0] and len(values[0]) < 12000:
                            result["code"] = values[0]
                            ok = True
                except ValueError:
                    pass
            text = ("登录回调已接收。请关闭此标签页并返回本地程序。" if ok else
                    "未完成授权。请返回本地程序。")
            # 浏览器页面中英并列 / bilingual page in the browser.
            body = (text + "\n" + i18n.tr(text, "en")).encode()
            self.send_response(200 if ok else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Callback


def _begin_login(authority, client, scope, challenge, progress):
    state = secrets.token_urlsafe(32)
    result = {}
    try:
        listener = _LocalCallback(("127.0.0.1", 0), _callback(state, result))
    except OSError:
        raise GraphError("无法在本机建立临时登录回调，请检查本地回环端口权限。") from None
    with listener:
        redirect = f"http://localhost:{listener.server_port}"
        params = dict(client_id=client, redirect_uri=redirect, response_type="code",
                      response_mode="query", state=state, scope=scope, prompt="select_account",
                      code_challenge=challenge, code_challenge_method="S256")
        progress("请在系统浏览器选择获授权的工作账户。4 分钟内完成登录。")
        try:
            opened = webbrowser.open(authority + "/authorize?" + urlencode(params))
        except (webbrowser.Error, OSError):
            opened = False
        if not opened:
            raise GraphError("无法启动默认浏览器，请检查本机默认浏览器设置。")
        deadline = time.monotonic() + 240
        listener.timeout = 0.5
        while not result and time.monotonic() < deadline:
            listener.handle_request()
    if "denied" in result:
        raise GraphError("登录已取消或未获同意。请核对单租户桌面应用和只读委托权限。")
    if not result.get("code"):
        raise GraphError("登录超时，请核对桌面应用重定向地址 http://localhost 后重试。")
    return redirect, result["code"]


def _filter_ok(value, since=None):
    prefix = "receivedDateTime ge "
    if not value.startswith(prefix) or not _STAMP.fullmatch(value[len(prefix):]):
        return False
    return since is None or value == prefix + since


def _page_params(query, limit=None, since=None):
    """允许固定排序与字段、有限条数、可选的收件时间下限及由 Graph 提供的分页位置。"""
    try:
        pairs = parse_qs(query, strict_parsing=True, keep_blank_values=True, max_num_fields=6)
    except ValueError:
        return None
    if any(len(v) != 1 or not v[0] for v in pairs.values()):
        return None
    values = {k: v[0] for k, v in pairs.items()}
    top = str(limit) if limit is not None else values.get("$top", "")
    if not re.fullmatch(r"[1-9][0-9]?", top) or int(top) > _MAX_MESSAGES:
        return None
    window = "$filter" in values or since is not None
    if window:
        lower = values.pop("$filter", "")
        if not _filter_ok(lower, since):
            return None
    # 按时间下限读取时从最早的开始，达到上限后下次可以从读到的位置继续。
    order = "receivedDateTime asc" if window else "receivedDateTime desc"
    fixed = {"$select": _SELECT, "$orderby": order, "$top": top}
    for key, value in fixed.items():
        if values.pop(key, value if limit is not None else None) != value:
            return None
    if window:
        fixed["$filter"] = lower
    if values and set(values) not in ({"$skip"}, {"$skiptoken"}):
        return None
    if "$skip" in values and not re.fullmatch(r"[0-9]{1,12}", values["$skip"]):
        return None
    if limit is not None and not values:
        return None
    return {**fixed, **values}


def _folder_params(query):
    """子文件夹列表：固定字段和条数，只接受 Graph 给的分页位置。"""
    try:
        pairs = parse_qs(query, strict_parsing=True, keep_blank_values=True, max_num_fields=4)
    except ValueError:
        return None
    if any(len(v) != 1 or not v[0] for v in pairs.values()):
        return None
    values = {k: v[0] for k, v in pairs.items()}
    fixed = {"$select": _FOLDER_SELECT, "$top": str(_MAX_MESSAGES)}
    for key, value in fixed.items():
        if values.pop(key, None) != value:
            return None
    if values and set(values) not in ({"$skip"}, {"$skiptoken"}):
        return None
    if "$skip" in values and not re.fullmatch(r"[0-9]{1,12}", values["$skip"]):
        return None
    return {**fixed, **values}


def _mail_target(target, mime):
    """只允许三种只读地址：收件箱（或其子文件夹）的邮件列表、它的子文件夹列表、单封邮件的原文。"""
    if len(target.path) > 12500:
        return False
    if mime:
        # 只允许经 quote(..., safe="") 编码的 Graph 标识，不允许任意路径。
        return (not target.query and re.fullmatch(
            _ROOT + r"/messages/" + _ENCODED_ID + r"/\$value", target.path) is not None)
    found = re.fullmatch(_ROOT + r"/mailFolders/" + _FOLDER + r"/(messages|childFolders)", target.path)
    if found is None:
        return False
    if found.group(1) == "childFolders":
        return _folder_params(target.query) is not None
    return _page_params(target.query) is not None


def _read(req, maximum, *, mime=False):
    """授权码仅 POST 到固定登录主机。邮箱数据仅 GET，所有重定向均拒绝。"""
    target = urlsplit(req.full_url)
    endpoint = (target.scheme, target.netloc, req.get_method())
    login = (endpoint == ("https", "login.microsoftonline.com", "POST") and
             re.fullmatch(r"/[a-fA-F0-9-]{36}/oauth2/v2.0/token", target.path)
             and not target.query and not req.has_header("Authorization"))
    graph = (endpoint == ("https", "graph.microsoft.com", "GET") and
             req.data is None and _mail_target(target, mime))
    if not (login or graph) or target.fragment:
        raise GraphError("只读连接拒绝未核准的地址或操作。")
    try:
        with build_opener(_NoRedirect()).open(req, timeout=_TIMEOUT) as response:
            if response.status != 200:
                raise GraphError("邮件服务未返回完整内容，已停止本批读取。")
            length = response.headers.get("Content-Length")
            expected = int(length) if length is not None else None
            if expected is not None and expected < 0:
                raise GraphError("服务返回的内容长度无效。")
            if expected is not None and expected > maximum:
                data = None
            else:
                data = response.read(maximum + 1)
            if data is None or len(data) > maximum:
                if mime:
                    raise _Skip("原信大于 32 MiB，已跳过，需人工核对。")
                raise GraphError("邮件服务返回的元数据超过本机限制。")
            if expected is not None and len(data) != expected:
                raise _Transient("连接中断，未处理不完整的邮件数据。")
            if mime and (not data or data.lstrip()[:1] in (b"{", b"[")):
                raise _Skip("未返回有效的 MIME 原信，需人工核对。")
            return data
    except HTTPError as exc:
        code = exc.code
        exc.close()
        if 300 <= code < 400:
            raise GraphError("服务要求跳转，只读连接已拒绝。") from None
        if login:
            raise GraphError("登录验证未通过，请核对租户、客户端 ID、桌面回调与授权配置。") from None
        if code == 404 and mime:
            raise _Skip("原信已移走或不可读取，需人工核对。") from None
        if "/users/" in target.path and code in (403, 404):
            # 共享邮箱：权限或地址不对。提示里不带邮箱地址。
            raise GraphError("无法读取共享邮箱：请核对本机设置里的邮箱地址，并请 IT 确认已批准 Mail.Read.Shared，"
                             "且你的账户对该共享邮箱有读取（完全访问）权限。") from None
        if code in _RETRY_CODES:
            wait = _retry_after(getattr(exc, "headers", None))
            text = ("邮件服务暂时限流，请稍后手动重试。" if code == 429 else
                    f"邮件服务返回 HTTP {code}，本批读取已停止。")
            raise _Transient(text, wait) from None
        msg = {
            401: "授权无效或已过期，请重新登录。",
            403: "账户未获只读权限，请核对本人邮箱的 Mail.Read 委托授权。",
            404: "找不到本人收件箱，请核对登录的工作账户。",
            429: "邮件服务暂时限流，请稍后手动重试。",
        }
        raise GraphError(msg.get(code, f"邮件服务返回 HTTP {code}，本批读取已停止。")) from None
    except (OSError, HTTPException, URLError, ValueError):
        if login:
            raise GraphError("连接失败或响应不完整，请检查网络和本机证书设置。") from None
        raise _Transient("连接失败或响应不完整，请检查网络和本机证书设置。") from None


def _patient(read, on_retry=None):
    """对暂时性错误自动重试：遵从 Retry-After，否则 2、4、8 秒退避。仍失败时抛出最后的错误。"""
    for attempt in range(1, _ATTEMPTS + 1):
        try:
            return read()
        except _Transient as exc:
            if attempt == _ATTEMPTS:
                raise GraphError(str(exc)) from None
            wait = exc.wait if exc.wait is not None else 2 ** attempt
            if on_retry:
                on_retry(attempt, wait, str(exc))
            _sleep(wait)


def _json(req):
    try:
        payload = json.loads(_read(req, _MAX_JSON))
    except (ValueError, RecursionError):
        raise GraphError("服务返回了无效的结构化数据。") from None
    if not isinstance(payload, dict):
        raise GraphError("邮件服务响应格式异常。")
    return payload


_RENEW_MARGIN = 300  # 访问令牌到期前 5 分钟换新
_MAX_LIFETIME = 86400


def check_ids(tenant, client):
    if not isinstance(tenant, str) or not isinstance(client, str):
        raise GraphError("请检查租户和应用程序客户端 ID。")
    tenant, client = tenant.strip(), client.strip()
    if not _UUID.fullmatch(tenant) or not _UUID.fullmatch(client):
        raise GraphError("请填写租户 GUID 和应用程序客户端 GUID，无需密码或密钥。")
    return tenant, client


class Session:
    """一次组织登录。访问令牌和续期令牌只保存在内存中，从不写入磁盘或日志。

    shared=False 读取本人邮箱，请求 Mail.Read；shared=True 读取共享邮箱，请求 Mail.Read.Shared。
    renew=False（手动读取）：不取续期令牌，访问令牌过期后需重新登录。
    renew=True（开着时定时读取）：额外请求 offline_access，在访问令牌到期前用内存中的续期令牌换新。
    续期被拒（如组织要求重新做 MFA）时抛出 SignInNeeded。close() 立即丢弃全部令牌。
    """

    # 两种都只能读取，不能发信、修改或删除。
    READ_SCOPES = ("Mail.Read", "Mail.Read.Shared")

    # 用系统时间而不是 monotonic：电脑睡眠时 monotonic 可能不走，醒来后会误以为令牌仍然有效。
    def __init__(self, tenant, client, progress, *, renew=False, shared=False, clock=time.time):
        tenant, client = check_ids(tenant, client)
        self.shared = bool(shared)
        self.PERMISSION = self.READ_SCOPES[1] if self.shared else self.READ_SCOPES[0]
        self._authority = f"{_LOGIN}/{tenant}/oauth2/v2.0"
        self._client = client
        self._renew = renew
        self._clock = clock
        self._access, self._expires, self._refresh = None, 0.0, None
        scope = self._scope()
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        redirect, code = _begin_login(self._authority, client, scope, challenge, progress)
        self._exchange(dict(client_id=client, code=code, code_verifier=verifier, scope=scope,
                            redirect_uri=redirect, grant_type="authorization_code"))
        if renew and not self._refresh:
            self.close()
            raise GraphError("未取得续期授权，无法定时读取。请让 IT 为该桌面应用批准 offline_access 委托权限。")

    def _scope(self):
        scope = _GRAPH + "/" + self.PERMISSION
        return scope + " offline_access" if self._renew else scope

    def _exchange(self, form):
        req = Request(self._authority + "/token", data=urlencode(form).encode(), method="POST",
                      headers={"Content-Type": "application/x-www-form-urlencoded"})
        info = _json(req)
        token = info.get("access_token")
        scopes = {x.removeprefix(_GRAPH + "/").casefold() for x in str(info.get("scope", "")).split()}
        # 不接受任何写入、发信或其他额外权限。只接受两种只读邮件权限和可选的基础身份范围
        # （定时读取另加 offline_access）。IT 同时批准两种只读权限时，两种模式都能用。
        permission = self.PERMISSION.casefold()
        allowed = {x.casefold() for x in self.READ_SCOPES} | {"openid", "profile", "email", "user.read"}
        if self._renew:
            allowed.add("offline_access")
        if permission not in scopes or not scopes <= allowed:
            self.close()
            raise GraphError("返回权限超出本次只读范围或缺少指定权限，请使用专用只读应用。")
        if (str(info.get("token_type", "")).casefold() != "bearer" or not isinstance(token, str)
                or not re.fullmatch(r"[\x21-\x7e]+", token)):
            self.close()
            raise GraphError("未取得有效的只读访问令牌。")
        life = info.get("expires_in")
        try:
            life = int(life)
        except (TypeError, ValueError):
            life = 3600
        life = min(max(life, 60), _MAX_LIFETIME)
        refresh = info.get("refresh_token") if self._renew else None
        if refresh is not None and (not isinstance(refresh, str) or not re.fullmatch(r"[\x21-\x7e]+", refresh)):
            refresh = None
        self._access, self._expires = token, self._clock() + life
        if self._renew:
            # 续期令牌可能轮换：始终只保留最新一个。
            self._refresh = refresh or self._refresh

    @property
    def renewable(self):
        return self._refresh is not None

    def token(self):
        """返回有效的访问令牌；临近到期时用内存中的续期令牌换新。"""
        if self._access and self._clock() < self._expires - _RENEW_MARGIN:
            return self._access
        if not self._refresh:
            if self._access and self._clock() < self._expires:
                return self._access
            self.close()
            raise SignInNeeded("登录已过期，请重新登录。")
        try:
            self._exchange(dict(client_id=self._client, grant_type="refresh_token",
                                refresh_token=self._refresh, scope=self._scope()))
        except SignInNeeded:
            raise
        except GraphError as exc:
            if str(exc).startswith("连接失败"):
                raise  # 网络问题：保留登录，稍后再试。
            self.close()
            raise SignInNeeded("续期登录未通过（组织可能要求重新验证），自动读取已暂停，请重新登录。") from None
        return self._access

    def close(self):
        self._access, self._expires, self._refresh = None, 0.0, None


def _get(url, token):
    return Request(url, method="GET", headers={
        "Authorization": "Bearer " + token, "Prefer": 'IdType="ImmutableId"',
        "Accept": "*/*", "Accept-Encoding": "identity",
    })


def _id(value):
    if not isinstance(value, str) or len(value) > 4096 or not _MESSAGE_ID.fullmatch(value):
        raise GraphError("服务返回了无效的邮件标识。")
    return quote(value, safe="")


def _pages(session, path, query, check, on_retry=None):
    """逐页读取一个列表地址。下一页只采用 Graph 给的分页位置，地址和其余参数由本机重新指定。"""
    base = _GRAPH + path
    url = base + "?" + urlencode(query)
    seen = set()
    for _ in range(200):
        if url in seen:
            raise GraphError("邮件服务返回重复分页，已停止读取。")
        seen.add(url)
        info = _patient(lambda: _json(_get(url, session.token())), on_retry)
        rows = info.get("value")
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise GraphError("邮件列表格式异常。")
        nxt = info.get("@odata.nextLink")
        yield from rows
        if nxt is None:
            return
        if not isinstance(nxt, str) or len(nxt) > 16384:
            raise GraphError("无效分页链接。")
        try:
            target = urlsplit(nxt)
            valid = (target.scheme == "https" and target.netloc == "graph.microsoft.com" and
                     target.path == path and not target.fragment)
        except ValueError:
            valid = False
        if not valid:
            raise GraphError("分页链接超出指定邮箱范围，已停止。")
        params = check(target.query)
        if params is None:
            raise GraphError("分页参数偏离指定邮箱的读取范围。")
        url = base + "?" + urlencode(params)
    raise GraphError("已达到本地分页限制，请缩小范围。")


def _items(session, path, top, since=None, on_retry=None):
    query = {"$select": _SELECT, "$orderby": "receivedDateTime desc", "$top": top}
    if since is not None:
        query["$orderby"] = "receivedDateTime asc"
        query["$filter"] = "receivedDateTime ge " + since
    return _pages(session, path, query, lambda q: _page_params(q, top, since), on_retry)


def check_mailbox(mailbox):
    """空字符串表示本人邮箱；否则必须是一个邮箱地址（例如 ap@example.com），返回小写形式。"""
    if not isinstance(mailbox, str):
        raise GraphError("邮箱地址格式无效，请填写完整的共享邮箱地址，或留空读取本人邮箱。")
    mailbox = mailbox.strip()
    if mailbox and (len(mailbox) > 254 or not _MAILBOX.fullmatch(mailbox)):
        raise GraphError("邮箱地址格式无效，请填写完整的共享邮箱地址，或留空读取本人邮箱。")
    return mailbox.lower()


def _root(mailbox):
    return "/v1.0/users/" + mailbox if mailbox else "/v1.0/me"


def _folders(session, root, on_retry=None):
    """收件箱及其全部子文件夹（逐层展开）。数量或层级超出上限时停止并报告，不会悄悄少读。"""
    found, queue = ["inbox"], [("inbox", 0)]
    while queue:
        folder, depth = queue.pop(0)
        path = f"{root}/mailFolders/{folder if folder == 'inbox' else _id(folder)}/childFolders"
        for row in _pages(session, path, {"$select": _FOLDER_SELECT, "$top": str(_MAX_MESSAGES)},
                          _folder_params, on_retry):
            child = row.get("id")
            _id(child)
            if child in found:
                continue
            found.append(child)
            if len(found) > _MAX_FOLDERS:
                raise GraphError(f"收件箱的子文件夹超过 {_MAX_FOLDERS} 个，已停止读取，请先整理文件夹或联系 IT。")
            count = row.get("childFolderCount")
            if isinstance(count, int) and count > 0:
                if depth + 1 >= _MAX_DEPTH:
                    raise GraphError(f"收件箱的子文件夹超过 {_MAX_DEPTH} 层，已停止读取，请先整理文件夹或联系 IT。")
                queue.append((child, depth + 1))
    return found


def _stamp(row):
    value = row.get("receivedDateTime")
    if isinstance(value, str):
        value = re.sub(r"\.[0-9]+Z$", "Z", value)
        if _STAMP.fullmatch(value):
            return value
    return None


def fetch(tenant: str, client: str, mailbox: str, limit: int,
          progress: Callable[[str], None], *, since: str | None = None, cap: int = CAP,
          on_listed: Callable[[list[str], dict], None] | None = None,
          on_skip: Callable[..., None] | None = None,
          on_retry: Callable[[int, int, str], None] | None = None,
          session: Session | None = None,
          already: Callable[[str], bool] | None = None,
          attempted: Callable[[list[str]], dict[str, str]] | None = None,
          subfolders: bool = False) -> Iterator[tuple[str, bytes]]:
    """逐封产出 (Graph ImmutableId, 原始 MIME)。

    仅限商业公有云工作账户。mailbox 为空字符串时读取本人收件箱；为邮箱地址时读取该共享邮箱的收件箱
    （登录账户需有读取权限，应用需 Mail.Read.Shared）。subfolders 为真时同时读取收件箱的全部子文件夹。
    since 为空时按收件时间倒序读取最近 limit（1–50）封；since 为 UTC 时间（如 2026-12-14T23:10:00Z）时，
    从最早的开始读取该时间及之后收到的全部邮件，最多 cap 封；超出时 complete 为 False，
    newest 是已读到的最晚收件时间，下次从这里继续即可读到其余邮件。
    on_listed 在下载前收到本批全部标识及 {complete, newest, folders}；on_skip(标识, 原因, 结果) 收到
    每封跳过（skipped）或重试后仍失败（failed）的邮件；on_retry(第几次, 等待秒数, 原因) 收到每次自动重试。
    progress 仅接收不含邮件和账户数据的简短状态。网络中断、限流和服务暂不可用会自动重试。
    session 为已登录的 Session 时复用它（定时读取），不再打开浏览器；为空时本次单独登录一次。
    already(标识) 为真时不再下载该邮件（调用方已在 on_listed 中为它记录了结果，例如之前已导入）。
    attempted(标识列表) 仅在增量读取时查询本邮箱的历史结果。先为未处理邮件保留配额，再重试此前失败或
    跳过的邮件，最后才计入已导入邮件。complete 只表示未处理邮件已全部列出，未获重试的数量另报 deferred。
    """
    if session is None:
        check_ids(tenant, client)
    if not isinstance(mailbox, str) or mailbox != mailbox.strip().lower():
        raise GraphError("邮箱地址格式无效，请填写完整的共享邮箱地址，或留空读取本人邮箱。")
    mailbox = check_mailbox(mailbox)
    if type(limit) is not int or not 1 <= limit <= _MAX_MESSAGES:
        raise GraphError("试用版每批仅读取 1 至 50 封邮件。")
    if since is not None and (not isinstance(since, str) or not _STAMP.fullmatch(since)):
        raise GraphError("上次读取时间格式无效。")
    if type(cap) is not int or not 1 <= cap <= 5000:
        raise GraphError("单次读取上限无效。")
    shared = bool(mailbox)
    if session is not None and getattr(session, "shared", shared) != shared:
        raise GraphError("当前登录的权限与要读取的邮箱不符，请重新登录。")
    def retry(attempt, wait, reason):
        progress(f"邮件服务暂时不可用，{wait} 秒后第 {attempt} 次自动重试。")
        if on_retry:
            on_retry(attempt, wait, reason)
    if session is None:
        session = Session(tenant, client, progress, shared=shared)
    root = _root(mailbox)
    folders = ["inbox"]
    if subfolders:
        progress("已完成只读登录，正在查找收件箱的子文件夹。")
        folders = _folders(session, root, retry)
    progress(f"正在获取邮件列表（{len(folders)} 个文件夹）。")
    # 先取完整列表再下载，调用方据此知道本批应有多少封，任何一封都不会无记录地遗漏。
    # 不能在扣除重叠窗口的旧记录之前截断：同一秒内可能收到超过 cap 封，单靠时间无法翻到下一批。
    quota = limit if since is None else cap
    found, seen = [], set()
    unseen = retries = 0
    for folder in folders:
        path = f"{root}/mailFolders/{folder if folder == 'inbox' else _id(folder)}/messages"
        top = limit if since is None else _MAX_MESSAGES
        rows = iter(_items(session, path, top, since, retry))
        remaining = quota + (since is not None)
        while remaining and (chunk := list(islice(rows, min(top, remaining)))):
            candidates = []
            for row in chunk:
                mid = row.get("id")
                _id(mid)
                stamp = _stamp(row)
                if since is not None and stamp is None:
                    raise GraphError("邮件列表缺少收件时间，已停止读取。")
                if mid in seen:
                    continue  # 同一封邮件在读取过程中被移动到另一个文件夹
                seen.add(mid)
                candidates.append((stamp or "", mid))
            previous = (attempted([mid for _, mid in candidates])
                        if since is not None and attempted and candidates else {})
            for stamp, mid in candidates:
                outcome = previous.get(mid)
                if outcome == "imported":
                    priority = 2
                elif outcome in ("skipped", "failed"):
                    priority = 1
                    retries += 1
                else:
                    priority = 0
                    remaining -= 1
                    unseen += 1
                found.append((priority, stamp, mid))
    # 每个文件夹已按时间排序，取各自最早的 quota + 1 封新邮件足够确定全局最早的一批。
    found.sort(key=lambda item: item[1], reverse=since is None)
    selected = sorted(found, key=lambda item: item[0])[:quota]
    selected.sort(key=lambda item: item[1], reverse=since is None)
    listed = [mid for _, _, mid in selected]
    stamps = [stamp for _, stamp, _ in selected if stamp]
    newest = max(stamps) if stamps else None
    if on_listed:
        info = dict(complete=since is None or unseen <= quota, newest=newest, folders=len(folders))
        deferred = retries - sum(priority == 1 for priority, _, _ in selected)
        if deferred:
            info["deferred"] = deferred
        on_listed(list(listed), info)
    for number, mid in enumerate(listed, 1):
        if already and already(mid):
            continue
        progress(f"只读获取第 {number} / {len(listed)} 封邮件。")
        url = _GRAPH + root + "/messages/" + _id(mid) + "/$value"
        try:
            data = _patient(lambda: _read(_get(url, session.token()), MAX_MIME, mime=True), retry)
        except _Skip as exc:
            progress(f"第 {number} 封已跳过。{exc}")
            if on_skip:
                on_skip(mid, str(exc), "skipped")
        except GraphError as exc:
            text = str(exc)
            if isinstance(exc, SignInNeeded) or "授权" in text or "权限" in text:
                raise
            # 自动重试后仍失败：记为失败待核，继续读取其余邮件。
            progress(f"第 {number} 封读取失败。{text}")
            if on_skip:
                on_skip(mid, "自动重试后仍未取得原信，需人工核对。", "failed")
        else:
            yield mid, data
            del data
    if not listed:
        progress("指定范围内没有找到邮件。")
