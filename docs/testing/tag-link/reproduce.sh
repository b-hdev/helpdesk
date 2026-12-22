# ---- reproduce.sh : run against a LOCAL disposable site only ----
BASE=${BASE:-http://127.0.0.1:8201}
ADMIN_PASSWORD=${ADMIN_PASSWORD:-admin}
RUN=$(date +%s); PASS="Local#Test-$RUN-x"; DIR=$(mktemp -d)

call() { curl -s -b "$DIR/$1" -c "$DIR/$1" -X "$2" "$BASE$3" \
  -H 'Content-Type: application/json' ${4:+-d "$4"}; }
login() { call "$1" POST /api/method/login "{\"usr\":\"$2\",\"pwd\":\"$3\"}" >/dev/null; }
code() { curl -s -o /dev/null -w '%{http_code}' -b "$DIR/a" "$@"; }

# Two customers; each opens a first ticket through the portal endpoint (this tags it)
login admin Administrator "$ADMIN_PASSWORD"
for c in a b; do
  call admin POST "/api/resource/User" \
    "{\"email\":\"$c-$RUN@example.com\",\"first_name\":\"$c\",\"user_type\":\"Website User\",\"send_welcome_email\":0,\"new_password\":\"$PASS\",\"roles\":[{\"role\":\"HD Customer\"}]}" >/dev/null
  login "$c" "$c-$RUN@example.com" "$PASS"
  call "$c" POST "/api/method/helpdesk.helpdesk.doctype.hd_ticket.api.new" \
    "{\"doc\":{\"subject\":\"Secret-$c-$RUN\",\"description\":\"body of $c\"}}" >/dev/null
done

# B's Tag Link row and B's ticket ID, both resolved as Administrator
LINK_B=$(call admin GET "/api/resource/Tag%20Link?filters=%5B%5B%22title%22,%22=%22,%22Secret-b-$RUN%22%5D%5D" \
  | sed -n 's/.*"name": *"\([^"]*\)".*/\1/p')
echo "B's Tag Link row: ${LINK_B:?not found}"
TICKET_B=$(call admin GET "/api/resource/Tag%20Link/$LINK_B" \
  | sed -n 's/.*"document_name": *"\([^"]*\)".*/\1/p')

echo "== As customer A =="
LIST=$(call a GET "/api/resource/Tag%20Link?fields=%5B%22document_name%22,%22title%22%5D&limit_page_length=0")
grep -q "Secret-a-$RUN" <<<"$LIST" && echo "list own subject:   visible"  || echo "list own subject:   hidden"
grep -q "Secret-b-$RUN" <<<"$LIST" && echo "list B's subject:   LEAKED"   || echo "list B's subject:   hidden"
echo "read B's row by name:  $(code "$BASE/api/resource/Tag%20Link/$LINK_B")"
echo "modify B's row:        $(code -X PUT -H 'Content-Type: application/json' -d '{"title":"CHANGED-BY-A"}' "$BASE/api/resource/Tag%20Link/$LINK_B")"
echo "open B's ticket body:  $(code "$BASE/api/resource/HD%20Ticket/$TICKET_B")"
rm -r "$DIR"
