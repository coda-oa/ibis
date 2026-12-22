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


class FakeInvoiceLinesClient:
    def get_all(self, path, collection_key, query=None):
        if path == "/invoice/invoice-lines":
            if query == "cql.allRecords=1":
                return (
                    [{"id": f"invoice-line-{index}"} for index in range(11)],
                    [],
                )
            return (
                [{"id": f"invoice-line-{index}"} for index in range(10)],
                ["/invoice/invoice-lines: collected 10 of 11 records"],
            )
        return ([], [])


def test__collect__invoice_lines__uses_all_records_query():
    snapshot = collect(FakeInvoiceLinesClient())

    assert len(snapshot.invoice_lines) == 11
    assert snapshot.warnings == ()
