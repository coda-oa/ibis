from ibis_folio.snapshot import FolioSnapshot, collect


class FakeClient:
    def get_all(self, path, collection_key, query=None):
        if path == "/orders/order-lines":
            return ([{"id": "line-1"}], ["one warning"])
        return ([], [])


def test__collect__fills_snapshot_and_keeps_warnings():
    snapshot = collect(FakeClient())

    assert isinstance(snapshot, FolioSnapshot)
    assert snapshot.order_lines == ({"id": "line-1"},)
    assert snapshot.invoices == ()
    assert snapshot.warnings == ("one warning",)
