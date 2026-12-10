import frappe
from frappe.tests.utils import FrappeTestCase

from helpdesk.test_utils import create_agent, create_contact, make_ticket

AGENT_EMAIL = "tag-link-agent@example.com"
CUSTOMER_A = "tag-link-customer-a@example.com"
CUSTOMER_B = "tag-link-customer-b@example.com"


class TestTagLinkPermission(FrappeTestCase):
    """`Tag Link` is world-readable in stock Frappe and leaks document titles
    (ticket subjects) across the customer boundary. `helpdesk.extends.tag_link`
    registers a permission query that scopes the doctype. These tests guard it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        create_agent(AGENT_EMAIL)
        create_contact("Customer A", CUSTOMER_A)
        create_contact("Customer B", CUSTOMER_B)
        # Two tickets, each tagged, so there is cross-customer data to leak.
        cls.ticket_a = make_ticket(subject="Secret A", raised_by=CUSTOMER_A)
        cls.ticket_a.add_tag("tag-a", "Red")
        cls.ticket_b = make_ticket(subject="Secret B", raised_by=CUSTOMER_B)
        cls.ticket_b.add_tag("tag-b", "Blue")

    def tearDown(self):
        frappe.set_user("Administrator")

    def _titles_visible_to(self, user):
        frappe.set_user(user)
        rows = frappe.get_list(
            "Tag Link",
            filters={"document_type": "HD Ticket"},
            fields=["document_name", "title"],
        )
        return {r.document_name for r in rows}

    def test_customer_cannot_read_other_tickets_tag_links(self):
        """A logged-in customer must not enumerate other customers' tickets."""
        visible = self._titles_visible_to(CUSTOMER_A)
        self.assertNotIn(self.ticket_b.name, visible)
        self.assertNotIn(self.ticket_a.name, visible)

    def test_agent_still_reads_all_tag_links(self):
        """Desk staff keep full visibility; the agent UI relies on it."""
        visible = self._titles_visible_to(AGENT_EMAIL)
        self.assertIn(self.ticket_a.name, visible)
        self.assertIn(self.ticket_b.name, visible)

    def test_direct_report_query_is_scoped(self):
        """The report/list endpoint used by `/api/resource/Tag Link` is scoped too."""
        frappe.set_user(CUSTOMER_A)
        rows = frappe.get_all("Tag Link", fields=["name"])
        frappe.set_user("Administrator")
        all_rows = frappe.get_all("Tag Link", fields=["name"])
        self.assertLess(len(rows), len(all_rows))
