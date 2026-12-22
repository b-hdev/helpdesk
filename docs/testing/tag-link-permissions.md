# Testing Tag Link permissions

How to check that a customer cannot read or change the tags of another customer's tickets.

## Background

Helpdesk tags each requester's first ticket with "First Ticket". Frappe stores that tag as a `Tag Link` row holding the ticket number (`document_name`) and the ticket subject (`title`).

Frappe gives the `All` role read, write and create on `Tag Link`. Since [frappe#41365](https://github.com/frappe/frappe/pull/41365) it filters lists by doctype, but not by document: a customer who may read their own HD Ticket still gets the tags of every HD Ticket. Ticket contents are not exposed, only the number and the subject.

`helpdesk/extends/tag_link.py` closes this with two hooks registered in `helpdesk/hooks.py`:

| Hook | Function | Covers |
| --- | --- | --- |
| `permission_query_conditions` | `tag_link_query` | Lists, reports, `get_value` |
| `has_permission` | `has_permission` | Reading one row by name, and writes |

Both are needed, because query conditions do not apply to a single document.

## Expected results

| Action | Without the fix | With the fix |
| --- | --- | --- |
| Customer A lists `Tag Link` | Sees A's and B's rows | Sees only A's rows |
| Customer A reads B's row by name | 200 | 403 |
| Customer A edits B's row | 200 | 403 |
| Agent lists `Tag Link` | Sees all rows | Sees all rows |
| Customer opens a ticket in the portal | Works, tagged | Works, tagged |

## Automated tests

Use a development site: the run creates users and tickets. Start the bench's redis first.

```bash
bench --site <site> set-config allow_tests true
bench --site <site> clear-cache
bench --site <site> run-tests --app helpdesk --module helpdesk.tests.test_tag_link_permission
```

| Test | Checks |
| --- | --- |
| `test_customer_lists_only_own_tag_links` | A's list has A's row and not B's |
| `test_customer_cannot_read_other_tag_link_by_name` | A may read their own row, and is refused B's |
| `test_customer_cannot_change_other_tag_link` | A's edit is refused and the stored title is unchanged |
| `test_agent_reads_all_tag_links` | An agent still sees both rows |

To confirm that the tests detect the problem, comment out the two `Tag Link` entries in `helpdesk/hooks.py`, clear the cache and run them again. The three customer tests must fail and the agent test must pass.

## Manual test over HTTP

This exercises the same rules through the REST API. Run it only on a local, disposable site.

Serve the site on its own port. With a `default_site` configured, `bench serve` can ignore the `Host` header and answer from another site.

```bash
bench --site <site> serve --port 8112 --noreload
```

Then, in another terminal, with your Administrator password:

```bash
# manual-test
BASE=${BASE:-http://127.0.0.1:8112}
ADMIN_PASSWORD=${ADMIN_PASSWORD:-admin}
RUN=$(date +%s)
PASS="Local#Test-$RUN-x"
DIR=$(mktemp -d)

call() { # call <session> <method> <path> [json]
  curl -s -b "$DIR/$1" -c "$DIR/$1" -X "$2" "$BASE$3" \
    -H 'Content-Type: application/json' ${4:+-d "$4"}
}
login() { call "$1" POST /api/method/login "{\"usr\":\"$2\",\"pwd\":\"$3\"}" >/dev/null; }

# 1. Two customers, each raising a first ticket through the portal endpoint
login admin Administrator "$ADMIN_PASSWORD"
for c in a b; do
  call admin POST /api/resource/User "{\"email\":\"$c-$RUN@example.com\",\"first_name\":\"$c\",\"user_type\":\"Website User\",\"send_welcome_email\":0,\"new_password\":\"$PASS\",\"roles\":[{\"role\":\"HD Customer\"}]}" >/dev/null
  login $c "$c-$RUN@example.com" "$PASS"
  call $c POST /api/method/helpdesk.helpdesk.doctype.hd_ticket.api.new \
    "{\"doc\":{\"subject\":\"Secret-$c-$RUN\",\"description\":\"test\"}}" >/dev/null
done

# 2. Name of B's Tag Link row, looked up as Administrator
LINK_B=$(call admin GET "/api/resource/Tag%20Link?filters=%5B%5B%22title%22,%22=%22,%22Secret-b-$RUN%22%5D%5D" |
  sed -n 's/.*"name": *"\([^"]*\)".*/\1/p')
echo "B's row: ${LINK_B:?not found, check the login and that the ticket was created}"

# 3. What customer A can do
LIST=$(call a GET "/api/resource/Tag%20Link?fields=%5B%22title%22%5D&limit_page_length=0")
grep -q "Secret-a-$RUN" <<<"$LIST" && echo "list, own row:    visible" || echo "list, own row:    hidden"
grep -q "Secret-b-$RUN" <<<"$LIST" && echo "list, B's row:    LEAKED" || echo "list, B's row:    hidden"
status() { curl -s -o /dev/null -w '%{http_code}' -b "$DIR/a" "$@"; }
echo "read B by name:   $(status "$BASE/api/resource/Tag%20Link/$LINK_B")"
echo "edit B's row:     $(status -X PUT -H 'Content-Type: application/json' -d '{"title":"Changed"}' "$BASE/api/resource/Tag%20Link/$LINK_B")"
rm -r "$DIR"
```

With the fix:

```text
list, own row:    visible
list, B's row:    hidden
read B by name:   403
edit B's row:     403
```

Without it, B's row shows `LEAKED` and both requests return 200.

## Troubleshooting

- **The fix seems to have no effect.** Hooks are cached. Run `bench --site <site> clear-cache` and restart the server.
- **A test using `frappe.get_all` shows every row.** `get_all` ignores permissions by design. Use `frappe.get_list` to test them.
- **Other custom rules.** Server Scripts of type Permission Query or custom permissions on `Tag Link` change the result. Compare with a clean site first.
