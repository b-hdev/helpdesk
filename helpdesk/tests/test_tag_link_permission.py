import frappe
from frappe.tests.utils import FrappeTestCase

from helpdesk.test_utils import create_agent, create_contact, make_ticket


class TestTagLinkPermission(FrappeTestCase):
    """Customers must not read or change the `Tag Link` rows of other customers'
    tickets, which carry the ticket subject. See `helpdesk.extends.tag_link`."""

    def setUp(self):
        run = frappe.generate_hash(length=6)
        self.agent = create_agent(f"tag-agent-{run}@example.com").name
        self.customer_a = create_contact(f"A {run}", f"tag-a-{run}@example.com")["user"]
        self.customer_b = create_contact(f"B {run}", f"tag-b-{run}@example.com")["user"]
        self.link_a = self._tagged_ticket(self.customer_a, f"Secret A {run}")
        self.link_b = self._tagged_ticket(self.customer_b, f"Secret B {run}")

    def _tagged_ticket(self, customer, subject):
        """Raise a first ticket as `customer`; return its "First Ticket" Tag Link."""
        with self.set_user(customer):
            ticket = make_ticket(subject=subject, raised_by=customer)
        link = frappe.db.get_value(
            "Tag Link", {"document_type": "HD Ticket", "document_name": ticket.name}
        )
        self.assertTrue(link, "the first ticket should have been tagged")
        return link

    def _listed_by(self, user):
        with self.set_user(user):
            # get_list applies permissions; get_all would ignore them
            return frappe.get_list("Tag Link", pluck="name", limit=0)

    def test_customer_lists_only_own_tag_links(self):
        listed = self._listed_by(self.customer_a)
        self.assertIn(self.link_a, listed)
        self.assertNotIn(self.link_b, listed)

    def test_customer_cannot_read_other_tag_link_by_name(self):
        with self.set_user(self.customer_a):
            frappe.get_doc("Tag Link", self.link_a).check_permission("read")
            with self.assertRaises(frappe.PermissionError):
                frappe.get_doc("Tag Link", self.link_b).check_permission("read")

    def test_customer_cannot_change_other_tag_link(self):
        title = frappe.db.get_value("Tag Link", self.link_b, "title")
        with self.set_user(self.customer_a):
            doc = frappe.get_doc("Tag Link", self.link_b)
            doc.title = "Changed"
            with self.assertRaises(frappe.PermissionError):
                doc.save()
        self.assertEqual(frappe.db.get_value("Tag Link", self.link_b, "title"), title)

    def test_agent_reads_all_tag_links(self):
        listed = self._listed_by(self.agent)
        self.assertIn(self.link_a, listed)
        self.assertIn(self.link_b, listed)
        with self.set_user(self.agent):
            frappe.get_doc("Tag Link", self.link_b).check_permission("read")
