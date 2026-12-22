import io, hashlib, json, zipfile
from PIL import Image
def js(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

class Pictures:
    """One ZIP per post, stored in SQLite. No image paths outside SQLite."""
    def __init__(self):
        self.items = {}
        self.hashes = {}

    def add(self, raw, method, seq=None):
        digest = hashlib.sha256(raw).hexdigest()
        if digest not in self.hashes:
            with Image.open(io.BytesIO(raw)) as im:
                w,h = im.size
                ext = {"PNG":"png","JPEG":"jpg","GIF":"gif","WEBP":"webp"}[im.format]
                im.verify()
            prefix = f"comments/{seq:03}" if seq else "body"
            name = f"{prefix}/{len(self.items)+1:03}.{ext}"
            self.items[name] = raw
            self.hashes[digest] = dict(file=name, w=w, h=h, sha256=digest)
        return dict(self.hashes[digest], method=method)

    def pack(self):
        if not self.items:
            return None
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as z:
            for k,v in self.items.items():
                z.writestr(k, v)
        return buf.getvalue()

def verify(db):
    require(db.execute("PRAGMA integrity_check").fetchone()[0]=="ok","SQLite 完整性检查失败")
    require(not db.execute("PRAGMA foreign_key_check").fetchall(),"存在孤立留言")
    for aid,body,n,expected,blob in db.execute("SELECT id,body,comment_count,image_count,media_zip FROM posts"):
        blob = read_media(db, aid, blob)
        refs = [b["image"] for b in json.loads(body) if "image" in b]
        rows = db.execute("SELECT images FROM comments WHERE post_id=?", (aid,)).fetchall()
        require(len(rows)==n, f"{aid} 入库后留言数量异常")
        for row in rows:
            refs.extend(json.loads(row[0]))
        if not blob:
            require(not expected and not refs,f"{aid} 图片包缺失")
            continue
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            require(set(z.namelist())=={p["file"] for p in refs} and len(z.namelist())==expected,f"{aid} 图片引用有误")
            for p in refs:
                data=z.read(p["file"])
                require(hashlib.sha256(data).hexdigest()==p["sha256"],f"{aid} 图片内容异常")


from contextlib import closing, contextmanager
from pathlib import Path
import re
import sqlite3

def media_path(db, month):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", month):
        raise ValueError("图片分库月份无效")
    main = Path(db.execute("PRAGMA database_list").fetchone()[2])
    return main.parent / "图片库" / (month + ".sqlite3")

def read_media(db, aid, value):
    if not isinstance(value, str):
        return value
    path = media_path(db, value)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as part:
        row = part.execute("SELECT data FROM media WHERE id=?", (aid,)).fetchone()
        require(row is not None, f"{path.name} 缺少图片包 {aid}")
        return row[0]

@contextmanager
def media_writer(db, aid, day):
    if db.execute("PRAGMA user_version").fetchone()[0] != 2:
        yield lambda blob: blob
        return
    old = db.execute("SELECT day FROM posts WHERE id=?", (aid,)).fetchone()
    month = (old[0] if old else day)[:7]
    path = media_path(db, month)
    path.parent.mkdir(exist_ok=True)
    if not path.exists() and db.execute("SELECT 1 FROM posts WHERE media_zip=? LIMIT 1", (month,)).fetchone():
        raise FileNotFoundError(path)
    # ATTACH before BEGIN IMMEDIATE so both files share a rollback transaction.
    db.execute("ATTACH DATABASE ? AS shard", (str(path),))
    try:
        for schema in ("main", "shard"):
            require(db.execute(f"PRAGMA {schema}.journal_mode").fetchone()[0]=="delete",
                    "分库写入要求 DELETE 日志模式")
            db.execute(f"PRAGMA {schema}.max_page_count={90000000 // db.execute(f'PRAGMA {schema}.page_size').fetchone()[0]}")
        def save(blob):
            if not blob:
                return None
            db.execute("CREATE TABLE IF NOT EXISTS shard.media(id TEXT PRIMARY KEY, data BLOB NOT NULL)")
            db.execute("INSERT OR REPLACE INTO shard.media VALUES (?,?)", (aid,blob))
            return month
        yield save
    finally:
        db.execute("DETACH DATABASE shard")
