from modules.premium_calculator import reconcile


def test_reconciliation_clean_document():
    doc = {
        "coverages": [{"base_premium": 800.00}, {"base_premium": 100.00}],
        "adjustments": [
            {"type": "Discount", "amount": -100.00},
            {"type": "Surcharge", "amount": 50.00},
            {"type": "Endorsement", "amount": 40.00},
            {"type": "Fee", "amount": 7.00},
        ],
        "total_premium": {"value": 897.00},
    }
    result = reconcile(doc)
    assert result["calculated_total"] == 897.00
    assert result["is_reconciled"] is True


def test_reconciliation_flags_wrong_total():
    doc = {"coverages": [{"base_premium": 500}], "adjustments": [], "total_premium": {"value": 510}}
    result = reconcile(doc)
    assert result["is_reconciled"] is False
    assert result["difference"] == -10.00
