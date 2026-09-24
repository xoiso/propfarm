import builtins
from unittest import mock

import pytest

from propfarm import billing


@pytest.fixture(autouse=True)
def ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(billing, "LEDGER", tmp_path / "ledger.csv")


def test_default_and_spend_and_set():
    assert billing.remaining_credit() == 125.0
    billing.record_spend(3.20, "MNQ")
    assert billing.remaining_credit() == pytest.approx(121.80)
    billing.set_credit(110.0)
    billing.record_spend(10.0, "NQ")
    assert billing.remaining_credit() == pytest.approx(100.0)


def test_split_cases():
    s = billing.split(3.2)
    assert (s.from_credit, s.from_card) == (3.2, 0) and "NOT charged" in s.source
    billing.set_credit(2.0)
    s = billing.split(3.2)
    assert s.from_credit == 2.0 and s.from_card == pytest.approx(1.2) and "CREDIT + YOUR BANK CARD" in s.source
    billing.set_credit(0.0)
    s = billing.split(3.2)
    assert s.from_card == 3.2 and s.source.startswith("YOUR BANK CARD")


def test_banner_shows_card_line_only_when_card_used():
    import main
    assert "BANK CARD WILL BE CHARGED" not in main.money_warning(3.2)
    billing.set_credit(1.0)
    w = main.money_warning(3.2)
    assert "YOUR BANK CARD WILL BE CHARGED $2.20" in w and "REMAINING CREDIT NOW:    $1.00" in w


def test_fetch_records_only_approved_spend():
    import main
    from propfarm.data import sources
    args = mock.Mock(symbols=["MNQ"], asset="futures", source="databento", start="2025-09-01", end="2026-09-01", max_cost=25.0)
    with mock.patch.object(sources, "databento_cost", return_value=3.2), mock.patch.object(sources, "_db_client") as c, \
         mock.patch.object(builtins, "input", return_value="no"):
        with pytest.raises(RuntimeError, match="not approved"):
            main.cmd_fetch(args)
        assert c.return_value.timeseries.get_range.call_count == 0
    assert billing.remaining_credit() == 125.0
