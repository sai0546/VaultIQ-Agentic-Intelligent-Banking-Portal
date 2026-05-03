import pandas as pd
import os

BASE       = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUSTOMERS  = pd.read_csv(os.path.join(BASE, "data", "customers.csv"))

# ─── Staff accounts (admin / manager / developer) ──────────────
STAFF_USERS = {
    "admin": {
        "password": "admin123",
        "name":     "System Administrator",
        "role":     "admin",
        "dept":     "Operations",
    },
    "manager": {
        "password": "manager123",
        "name":     "Preethi Nair",
        "role":     "manager",
        "dept":     "Business Intelligence",
    },
    "developer": {
        "password": "dev123",
        "name":     "Rohan Mehta",
        "role":     "developer",
        "dept":     "Platform Engineering",
    },
}

STAFF_ROLES = {"admin", "manager", "developer"}


# ══════════════════════════════════════════════════════════════
#  LOGIN
# ══════════════════════════════════════════════════════════════

def login(username: str, password: str) -> dict | None:
    """
    Verifies credentials.
    Returns user dict on success, None on failure.
    Staff roles: admin | manager | developer
    Customer role: customer
    """
    u = username.strip()
    p = password.strip()

    # Staff check
    staff = STAFF_USERS.get(u)
    if staff and staff["password"] == p:
        return {
            "customer_id": None,
            "name":        staff["name"],
            "username":    u,
            "role":        staff["role"],
            "dept":        staff["dept"],
        }

    # Customer check
    row = CUSTOMERS[
        (CUSTOMERS["username"] == u) &
        (CUSTOMERS["password"] == p)
    ]
    if not row.empty:
        r = row.iloc[0]
        return {
            "customer_id": int(r["customer_id"]),
            "name":        str(r["name"]),
            "username":    str(r["username"]),
            "role":        "customer",
            "dept":        None,
        }

    return None


# ══════════════════════════════════════════════════════════════
#  AUTHORIZATION
# ══════════════════════════════════════════════════════════════

def enforce_access(logged_in_user: dict, requested_customer_id: int) -> tuple[bool, str]:
    """
    Rules:
      - admin / manager / developer → can access ANY customer's data
      - Customer → can ONLY access their OWN data
    """
    if logged_in_user is None:
        return False, "Not logged in. Please log in first."

    role = logged_in_user.get("role", "customer")

    if role in STAFF_ROLES:
        return True, ""

    own_id = logged_in_user.get("customer_id")
    if own_id != requested_customer_id:
        row            = CUSTOMERS[CUSTOMERS["customer_id"] == requested_customer_id]
        requested_name = row.iloc[0]["name"] if not row.empty else f"ID {requested_customer_id}"
        own_name       = logged_in_user.get("name", "you")
        return (
            False,
            f"Access denied. You are logged in as {own_name} (ID {own_id}). "
            f"You cannot access {requested_name}'s account data. "
            f"Please ask only about your own account."
        )

    return True, ""


# ══════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════

def get_customer_id_from_name(name: str) -> int | None:
    name_lower = name.strip().lower()
    for _, row in CUSTOMERS.iterrows():
        if name_lower in str(row["name"]).lower() or \
           name_lower == str(row["username"]).lower():
            return int(row["customer_id"])
    return None


def is_logged_in(session_user: dict | None) -> bool:
    return session_user is not None
