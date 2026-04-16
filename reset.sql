DROP TABLE IF EXISTS "user";
CREATE TABLE "user" (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL,
    hashed_password TEXT NOT NULL
);


DROP TABLE IF EXISTS "document";
CREATE TABLE "document" (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    path TEXT NOT NULL,
    owner_id INTEGER,
    security_level TEXT NOT NULL
);

