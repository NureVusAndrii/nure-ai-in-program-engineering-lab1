"""ЛР3: власні сценарії учасників (не з відповіді AI).

Автор кожного сценарію вказаний у docstring; походження — docs/lab-03.md §3.
"""

import pytest


def test_closed_stays_closed_in_list_after_rejected_reopen(client, make_issue):
    """Вус А. М. AC-05-04, §7 T-07/T-08: після відмов 409 закрита заявка не
    з'являється у фільтрі status=OPEN і лишається у status=CLOSED."""
    issue = make_issue()
    iid = issue["id"]
    client.patch(f"/issues/{iid}/status", json={"status": "CLOSED"})
    for target in ("OPEN", "IN_PROGRESS", "OPEN"):
        assert client.patch(f"/issues/{iid}/status", json={"status": target}).status_code == 409
    assert client.get("/issues", params={"status": "OPEN"}).json() == []
    assert [i["id"] for i in client.get("/issues", params={"status": "CLOSED"}).json()] == [iid]
