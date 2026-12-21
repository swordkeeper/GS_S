import io, hashlib, json, zipfile
from PIL import Image
def js(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

class Pictures:
    """One ZIP per post, stored inside the post row. No image paths outside SQLite."""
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

