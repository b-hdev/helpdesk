"""Row-level visibility for the framework's `Tag Link` doctype.

`Tag Link` stores, for every tagged document, its `document_type`,
`document_name` and a human-readable `title` (for an HD Ticket, the subject).
In stock Frappe the doctype grants `read` to the built-in `All` role and ships
no `permission_query_conditions`, so any authenticated user can list the tags of
every document on the site regardless of that document's own permissions.

On a Helpdesk instance this crosses the customer boundary: a logged-in contact
can enumerate the IDs and subjects of every other customer's tickets with a
single request to `/api/resource/Tag Link`. Helpdesk itself makes the leak
reachable by tagging each requester's first ticket ("First Ticket"), which
writes the ticket subject into `Tag Link.title`.

The customer portal never surfaces tags, so the fix scopes `Tag Link` to the
rows a non-privileged user owns. Desk staff (agents, managers, System Managers,
Administrator) keep full visibility, which the agent UI relies on.
"""

import frappe

# Roles that legitimately need to read every tag (desk and agent tooling).
PRIVILEGED_ROLES = frozenset(
    {"System Manager", "Agent", "Agent Manager", "HD Agent"}
)


def tag_link_query(user: str | None = None) -> str:
    """Return a SQL condition limiting which `Tag Link` rows `user` may read.

    Registered through ``permission_query_conditions`` in ``hooks.py``. Returns
    an empty string (no restriction) for privileged users and a condition that
    limits everyone else to the rows they own.
    """
    user = user or frappe.session.user

    if user == "Administrator" or PRIVILEGED_ROLES.intersection(
        frappe.get_roles(user)
    ):
        return ""

    return f"(`tabTag Link`.`owner` = {frappe.db.escape(user)})"
