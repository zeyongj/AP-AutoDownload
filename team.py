"""Private, loopback-only gateway contract. The identity proxy authenticates users."""
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import stat
from urllib.parse import urlsplit

SCANNER = 'scanner'
SUPERVISOR = 'supervisor'
_ROLES = (SCANNER, SUPERVISOR)
# Accept v0.8.0 names only when loading the private gateway configuration.
_LEGACY = {'entry': SCANNER, 'reviewer': SUPERVISOR}

_SHARED = frozenset({
    '/team-status', '/queue', '/queue-action',
    '/info', '/import', '/history', '/dashboard', '/outputs', '/page',
    '/pdf-page', '/download', '/express-copy', '/hold', '/reopen', '/auto-status', '/claim-check',
})
_SUPERVISOR_ONLY = frozenset({
    '/scanners', '/scanner-add', '/scanner-access',
    '/audit', '/release-hold', '/roster', '/roster-add', '/roster-remove', '/claim-publish', '/publish',
})
_MAX_CONFIG = 1024 * 1024
_USER = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}')
_LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('Duplicate configuration property.')
    return result


def _config(path):
    """Read one private regular file. Avoid including any of its content in diagnostics."""
    path = Path(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError
    with path.open('rb') as handle:
        opened = os.fstat(handle.fileno())
        if not os.path.samestat(before, opened) or not stat.S_ISREG(opened.st_mode):
            raise ValueError
        if os.name == 'posix' and opened.st_mode & 0o077:
            raise ValueError
        data = handle.read(_MAX_CONFIG + 1)
    if len(data) > _MAX_CONFIG:
        raise ValueError
    obj = json.loads(data.decode('utf-8-sig'), object_pairs_hook=_unique)
    if not isinstance(obj, dict) or obj.keys() != {'origin', 'gatewayKey', 'users'}:
        raise ValueError
    return obj


def _authority(origin):
    """Return a browser-serialized HTTPS authority. No paths, credentials or delimiters."""
    if not isinstance(origin, str) or not re.fullmatch(r'https://[a-zA-Z0-9.:\[\]-]+', origin):
        raise ValueError
    parsed = urlsplit(origin)
    host, port = parsed.hostname, parsed.port
    if not host or parsed.netloc.endswith(':') or port == 0:
        raise ValueError
    if ':' in host:
        if not re.fullmatch(r'\[[a-fA-F0-9:.]+\](?::[0-9]+)?', parsed.netloc):
            raise ValueError
        host = '[' + ipaddress.IPv6Address(host).compressed + ']'
    elif len(host) > 253 or any(not _LABEL.fullmatch(label) for label in host.split('.')):
        raise ValueError
    elif host.rsplit('.', 1)[-1].isdigit():
        host = str(ipaddress.IPv4Address(host))
    return host if port in (None, 443) else f'{host}:{port}'


def _single(headers, field):
    # HTTPMessage.items() preserves duplicates, including different header casing.
    values = [value for key, value in headers.items() if key.lower() == field]
    return values[0] if len(values) == 1 and isinstance(values[0], str) else None


class Team:
    """Authorize one shared AP workspace with separate permissions for review actions."""

    def __init__(self, config_path: Path):
        try:
            config = _config(config_path)
            self.host = _authority(config['origin'])
            self.origin = 'https://' + self.host
            gateway = config['gatewayKey']
            users = config['users']
            if (not isinstance(gateway, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43,}', gateway)
                    or len(set(gateway)) < 10):
                raise ValueError
            if not isinstance(users, dict) or not users:
                raise ValueError
            users = {name: _LEGACY.get(role, role) for name, role in users.items()}
            if any(not _USER.fullmatch(name) or role not in _ROLES for name, role in users.items()):
                raise ValueError
        except (ValueError, TypeError, OSError, RecursionError):
            raise ValueError('Invalid or inaccessible private team configuration.') from None
        self.configured = users.copy()
        self._users = users
        self._disabled = set()
        self._versions = {}
        self._gateway = gateway.encode('ascii')
        self._session = secrets.token_bytes(32)

    @staticmethod
    def valid_id(value):
        return isinstance(value, str) and _USER.fullmatch(value) is not None

    def load_scanners(self, rows):
        # Called only at startup or under the server's writer lock after commit.
        # The private gateway file remains the sole source of Supervisor roles.
        users = self.configured.copy()
        disabled, versions = set(), {}
        for row in rows:
            user = row['id']
            if not self.valid_id(user):
                raise ValueError('Invalid Scanner directory.')
            if row['source'] == 'added':
                users.setdefault(user, SCANNER)
            if users.get(user) == SCANNER:
                versions[user] = row['version']
                if not row['enabled']:
                    disabled.add(user)
        self._users, self._disabled, self._versions = users, disabled, versions

    def user(self, headers):
        key = _single(headers, 'x-ap-gateway')
        if not key or not key.isascii() or not hmac.compare_digest(key.encode('ascii'), self._gateway):
            return None
        user = _single(headers, 'x-ap-user')
        return user if user in self._users and user not in self._disabled else None

    def role(self, headers):
        return self._users.get(self.user(headers))

    @staticmethod
    def allowed(role, path):
        if not isinstance(path, str) or role not in _ROLES:
            return False
        return path in _SHARED or (role == SUPERVISOR and path in _SUPERVISOR_ONLY)

    def _id(self, user):
        if not isinstance(user, str) or user not in self._users:
            raise ValueError('Unknown team identity.')
        return user.encode('ascii')

    def members(self):
        return [dict(actor=self.audit_id(user), role=role) for user, role in self._users.items()
                if user not in self._disabled]

    def key(self, user):
        """Per-user request token valid only for this server process."""
        identity = self._id(user)
        generation = str(self._versions.get(user, 1)).encode('ascii')
        return hmac.digest(self._session, b'session\x00' + identity + b'\x00' + generation, 'sha256').hex()

    def audit_id(self, user):
        """Pseudonym stable across restarts with the same gateway secret."""
        self._id(user)
        return self.scanner_actor(user)

    def scanner_actor(self, user):
        # Also needed inside the transaction that first provisions a Scanner.
        if not self.valid_id(user):
            raise ValueError('Invalid team identity.')
        return hmac.digest(self._gateway, b'audit\x00' + user.encode('ascii'), 'sha256')[:16].hex()
