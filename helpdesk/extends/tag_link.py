"""Row-level visibility for the framework's `Tag Link` doctype.

`Tag Link` stores, for every tagged document, its `document_type`,
`document_name` and a human-readable `title` (for an HD Ticket, the subject).
Frappe grants the built-in `All` role read, write and create on it, and its own
`permission_query_conditions` only filters by *doctype*: a user who may read
some HD Ticket gets the tags of every HD Ticket.

On a Helpdesk instance this crosses the customer boundary: a logged-in contact
can enumerate the IDs and subjects of other customers' tickets through
`/api/resource/Tag Link`, and edit those rows. Helpdesk itself makes this
reachable by tagging each requester's first ticket ("First Ticket"), which
writes the ticket subject into `Tag Link.title`.

The customer portal never surfaces tags, so both hooks scope `Tag Link` to the
rows a non-privileged user owns. Desk staff (agents, managers, System Managers,
Administrator) keep full visibility, which the agent UI relies on.

See `docs/testing/tag-link-permissions.md` for how to test this.
"""

import frappe

# Roles that legitimately need to read every tag (desk and agent tooling).
PRIVILEGED_ROLES = frozenset({"System Manager", "Agent", "Agent Manager", "HD Agent"})


def _is_privileged(user: str) -> bool:
    return user == "Administrator" or bool(
        PRIVILEGED_ROLES.intersection(frappe.get_roles(user))
    )


def tag_link_query(user: str | None = None) -> str:
    """Return a SQL condition limiting which `Tag Link` rows `user` may list.

    Registered through ``permission_query_conditions`` in ``hooks.py``. Frappe
    combines it with its own doctype filter using AND.
    """
    user = user or frappe.session.user
    if _is_privileged(user):
        return ""

    return f"(`tabTag Link`.`owner` = {frappe.db.escape(user)})"


def has_permission(doc, ptype: str | None = None, user: str | None = None) -> bool:
    """Apply the same rule to a single row, for reads by name and for writes.

    Registered through ``has_permission`` in ``hooks.py``, because query
    conditions only cover lists. The owner is read from the database rather than
    trusted from ``doc``, which may be built from request data. Tagging a ticket
    is unaffected, since Frappe inserts the row with ignore_permissions.
    """
    user = user or frappe.session.user
    if _is_privileged(user):
        return True

    return frappe.db.get_value("Tag Link", doc.name, "owner") == user
