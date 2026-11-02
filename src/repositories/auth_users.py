from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()

# 仅供本地练习的测试用户。
# 把下面两处占位符替换成生成的 Argon2 哈希，不能填明文密码。
TEST_USERS = {
    "user_a": {
        "username": "user_a",
        "hashed_password": "$argon2id$v=19$m=65536,t=3,p=4$Gw/kcK7+HYdYNZXvAAiWGg$RKXch0uIxYsEmkXXSvWPXXX26VsQxAyKXjWD5Boxz/A",
    },
    "user_b": {
        "username": "user_b",
        "hashed_password": "$argon2id$v=19$m=65536,t=3,p=4$edMXrR1z1taAZyeBJI4l4Q$N5Y6vPlfYNgzpE1ezH2EXZLgHB+4CgL36G/6McJ/Hz0",
    },
    "admin": {
        "username": "admin",
        "hashed_password": "$argon2id$v=19$m=65536,t=3,p=4$Vvxd84p/r8rmn9DjOPWHbw$vXvl9rDtG8Xmd/NOn8yagwaLDYzzNrltKPnFVJeiBPA",
    },
}


def get_user(username: str) -> dict | None:
    return TEST_USERS.get(username)