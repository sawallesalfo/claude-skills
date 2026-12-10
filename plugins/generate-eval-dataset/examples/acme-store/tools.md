# Tools of the Acme Store agent (fictional example)

- `search_policy(query: str)` returns passages of the refund policy.
- `get_order(order_id: str)` returns the order record: total, purchase date, status.
- `request_approval(order_id: str, reason: str)` opens a manager approval ticket.

Test fixture used by the questions: order 4411 total is 640 EUR, bought 12 days ago.
