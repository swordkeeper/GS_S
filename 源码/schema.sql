-- Structure only. Contains no article or comment records.
PRAGMA foreign_keys=ON;
PRAGMA user_version=1;

CREATE TABLE posts(
 id TEXT PRIMARY KEY, day TEXT NOT NULL, clock TEXT NOT NULL, title TEXT NOT NULL,
 url TEXT NOT NULL, source TEXT NOT NULL, captured TEXT,
 state TEXT NOT NULL CHECK(state IN ('ok','silent','partial','unknown')),
 expected INTEGER, comment_count INTEGER NOT NULL, image_count INTEGER NOT NULL,
 note TEXT NOT NULL, body TEXT NOT NULL CHECK(json_valid(body)),
 extra_text TEXT, media_zip BLOB
);

CREATE INDEX post_dates ON posts(day DESC,clock DESC,id DESC);

CREATE TABLE comments(
 post_id TEXT NOT NULL REFERENCES posts(id), seq INTEGER NOT NULL,
 parent_seq INTEGER, indent_px INTEGER, nick TEXT NOT NULL, region TEXT,
 shown TEXT, author INTEGER NOT NULL, likes INTEGER, text TEXT NOT NULL,
 images TEXT NOT NULL CHECK(json_valid(images)), raw_label TEXT, timestamp INTEGER,
 PRIMARY KEY(post_id,seq),
 CHECK(parent_seq IS NULL OR parent_seq < seq),
 FOREIGN KEY(post_id,parent_seq) REFERENCES comments(post_id,seq)
) WITHOUT ROWID;

CREATE TABLE info(key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
