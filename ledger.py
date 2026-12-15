"""本地单进程验证用台账。只收字节，既不连接邮箱也不发送邮件。

调用方负责验证 PDF 内容、规范化业务键和证据摘要，并在启动时调用 recover()。
用专用本地目录，所在卷须支持硬链接。数据库仅存邮件摘要和长度，不存原文。
"""
import hashlib
import os
from pathlib import Path
import sqlite3
import unicodedata
import uuid


def _check(path, expected):
    if path.is_symlink() or not path.is_file():
        raise OSError(f"文件缺失或不是普通文件：{path}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise OSError(f"文件摘要不符：{path}")


class Ledger:
    def __init__(self, db_path):
        self.db = sqlite3.connect(str(db_path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA foreign_keys = ON;
            PRAGMA synchronous = FULL;
            CREATE TABLE IF NOT EXISTS mail(
                mail_id TEXT PRIMARY KEY, size INTEGER NOT NULL,
                received_utc TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS jobs(
                business_key TEXT PRIMARY KEY, mail_id TEXT NOT NULL REFERENCES mail,
                evidence_hash TEXT NOT NULL, target TEXT NOT NULL, path_key TEXT UNIQUE,
                phase TEXT NOT NULL CHECK(phase IN ('READY','STAGED','DONE')),
                stage TEXT, digest TEXT
            );
            CREATE TABLE IF NOT EXISTS decisions(
                mail_id TEXT REFERENCES mail, business_key TEXT,
                status TEXT NOT NULL, reason TEXT NOT NULL,
                updated_utc TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(mail_id, business_key)
            );
        """)

    def close(self):
        self.db.close()

    def ingest(self, raw: bytes):
        mail_id = hashlib.sha256(raw).hexdigest()
        with self.db:
            result = self.db.execute(
                "INSERT OR IGNORE INTO mail(mail_id,size) VALUES (?,?)", (mail_id, len(raw)))
        return mail_id, result.rowcount == 1

    def _job(self, key):
        return self.db.execute("SELECT * FROM jobs WHERE business_key=?", (key,)).fetchone()

    def _hold(self, mid, key):
        row = self.db.execute("""
            SELECT status FROM decisions WHERE mail_id=? AND business_key=?
            AND status IN ('WAIT','CONFLICT')""", (mid, key)).fetchone()
        return row[0] if row else None

    def _record(self, mid, key, status, reason):
        with self.db:
            self.db.execute("""
                INSERT OR REPLACE INTO decisions(mail_id,business_key,status,reason)
                VALUES (?,?,?,?)""", (mid, key, status, reason))
        return status

    def pause(self, mail_id, business_key, reason):
        self._record(mail_id, business_key, "WAIT", str(reason))

    def issues(self):
        return [dict(row) for row in self.db.execute("""
            SELECT d.*, j.target, j.stage FROM decisions d
            LEFT JOIN jobs j USING (business_key)
            WHERE status IN ('WAIT','CONFLICT') ORDER BY updated_utc, mail_id, business_key""")]

    def resume(self, mail_id, business_key):
        """人工解除 WAIT。冲突须先重新核对业务键和证据，不在此处覆盖旧件。"""
        if self._hold(mail_id, business_key) != "WAIT":
            return False
        job = self._job(business_key)
        with self.db:
            if job and job["mail_id"] == mail_id:
                if job["phase"] == "READY":
                    # 未发布的占位可在重新 reserve 时另选路径。
                    self.db.execute("DELETE FROM jobs WHERE business_key=?", (business_key,))
                elif (job["phase"] == "STAGED" and not os.path.lexists(job["target"])
                      and not os.path.lexists(job["stage"])):
                    self.db.execute("DELETE FROM jobs WHERE business_key=?", (business_key,))
                else:
                    try:
                        self._finish(job)
                    except OSError as exc:
                        self.pause(mail_id, business_key, exc)
                        return False
            self.db.execute("""
                UPDATE decisions SET status='RESUMED', updated_utc=CURRENT_TIMESTAMP
                WHERE mail_id=? AND business_key=?""", (mail_id, business_key))
        return True

    def verify(self, job):
        owner, key = job["mail_id"], job["business_key"]
        if job["phase"] != "DONE" or self._hold(owner, key):
            return False
        try:
            _check(Path(job["target"]), job["digest"])
        except OSError as exc:
            self.pause(owner, key, exc)
            return False
        return True

    def reserve(self, mail_id: str, business_key: str, evidence_hash: str, target: Path):
        hold = self._hold(mail_id, business_key)
        if hold:
            return hold
        if not business_key.strip() or not evidence_hash.strip():
            return self._record(mail_id, business_key, "WAIT", "缺少业务键或证据摘要")
        target = Path(target)
        target = target.parent.resolve() / target.name
        path_key = unicodedata.normalize("NFC", str(target)).casefold()
        job = self._job(business_key)
        if job:
            if job["evidence_hash"] != evidence_hash:
                return self._record(mail_id, business_key, "CONFLICT", "同一业务键的证据不同")
            if job["phase"] == "DONE":
                owner = job["mail_id"]
                if not self.verify(job):
                    return "WAIT"
                if owner != mail_id:
                    return self._record(mail_id, business_key, "DUPLICATE", owner)
                return "DONE"
            if job["mail_id"] != mail_id:
                return "WAIT"
            if job["phase"] == "STAGED":
                return "WAIT"  # 先执行 recover()，不要再次写入。
            if job["path_key"] != path_key:
                return self._record(mail_id, business_key, "WAIT", "未发布任务的路径已变更")
            return "READY"
        if os.path.lexists(target) or self.db.execute(
                "SELECT 1 FROM jobs WHERE path_key=?", (path_key,)).fetchone():
            return self._record(mail_id, business_key, "WAIT", f"目标路径已被占用：{target}")
        with self.db:
            self.db.execute("""
                INSERT INTO jobs(business_key,mail_id,evidence_hash,target,path_key,phase)
                VALUES (?,?,?,?,?,'READY')""", (business_key, mail_id, evidence_hash,
                                                str(target), path_key))
        return "READY"

    def publish(self, business_key: str, data: bytes):
        job = self._job(business_key)
        if not job or job["phase"] != "READY" or self._hold(job["mail_id"], business_key):
            raise ValueError("任务没有可发布的占位")
        target = Path(job["target"])
        stage = target.with_name(f".invoice-{uuid.uuid4().hex}.part")
        try:
            if not data:
                raise ValueError("文件为空")
            target.parent.mkdir(parents=True, exist_ok=True)
            # 先提交意图。中途掉电时，半写入的文件绝不会被当作成品。
            with self.db:
                self.db.execute("""
                    UPDATE jobs SET phase='STAGED', stage=?, digest=? WHERE business_key=?""",
                    (str(stage), hashlib.sha256(data).hexdigest(), business_key))
            with stage.open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            self._finish(self._job(business_key))
        except (OSError, ValueError) as exc:
            self.pause(job["mail_id"], business_key, exc)
            raise

    def _finish(self, job):
        target = Path(job["target"])
        if job["phase"] == "DONE":
            _check(target, job["digest"])
            return
        stage = Path(job["stage"])
        if not os.path.lexists(target):
            _check(stage, job["digest"])
            os.link(stage, target)  # 同卷原子创建，绝不覆盖已有目标。
        _check(target, job["digest"])
        if os.path.lexists(stage):
            if stage.is_symlink() or not stage.samefile(target):
                raise OSError(f"目标与临时文件来源不同：{target}")
            stage.unlink()
        with self.db:
            self.db.execute("""
                UPDATE jobs SET phase='DONE', stage=NULL WHERE business_key=?""",
                (job["business_key"],))

    def recover(self):
        """仅在单写者启动时运行，已暂停任务必须由用户解除。"""
        for job in self.db.execute("SELECT * FROM jobs WHERE phase!='READY'").fetchall():
            mid, key = job["mail_id"], job["business_key"]
            if not self._hold(mid, key):
                try:
                    self._finish(job)
                except OSError as exc:
                    self.pause(mid, key, exc)

