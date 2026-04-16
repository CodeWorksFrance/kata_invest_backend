INSERT INTO 'user'
    (id, username, hashed_password)
    VALUES
    (1, 'admin', '5f4dcc3b5aa765d61d8327deb882cf99'),   -- password
    (2, 'user',  '5f4dcc3b5aa765d61d8327deb882cf99');


INSERT INTO 'document'
    (id, title, path, owner_id, security_level)
    VALUES
    (1, 'one',   'one.txt',    2, 'public'),
    (2, 'two',   'two.txt',    1, 'public'),
    (3, 'three', 'three.txt',  1, 'public');
