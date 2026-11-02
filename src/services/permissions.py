KNOWN_CLIENTS = {"C01", "C02"}

USER_PERMISSIONS = {
    "user_a": {
        "role": "analyst",
        "client_ids": {"C01"},
    },
    "user_b": {
        "role": "analyst",
        "client_ids": {"C02"},
    },
    "admin": {
        "role": "admin",
        "client_ids": set(),
    },
}


def allowed_client_ids(username: str) -> set[str]:
    permission = USER_PERMISSIONS.get(username)

    # 没配置权限，默认不能访问任何客户。
    if permission is None:
        return set()

    if permission["role"] == "admin":
        return KNOWN_CLIENTS.copy()

    return permission["client_ids"] & KNOWN_CLIENTS


def can_access_client(username: str, client_id: str) -> bool:
    return client_id in allowed_client_ids(username)