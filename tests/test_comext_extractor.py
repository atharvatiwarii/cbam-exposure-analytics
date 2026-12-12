import pytest

from extract_comext_cn8 import decode_jsonstat


def sample_jsonstat():
    return {
        "id": ["freq", "reporter", "partner", "product", "flow", "indicators", "time_period"],
        "size": [1, 1, 1, 2, 1, 2, 2],
        "dimension": {
            "freq": {"category": {"index": {"A": 0}}},
            "reporter": {"category": {"index": {"DE": 0}}},
            "partner": {"category": {"index": {"IN": 0}}},
            "product": {"category": {"index": {"72081000": 0, "72082000": 1}}},
            "flow": {"category": {"index": {"1": 0}}},
            "indicators": {"category": {"index": {"VALUE_IN_EUROS": 0, "QUANTITY_IN_100KG": 1}}},
            "time_period": {"category": {"index": {"2024": 0, "2025": 1}}},
        },
        "value": [1, 2, 3, 4, 5, 6, 7, 8],
        "status": [None, None, None, None, None, None, None, None],
    }


def test_decode_comext_jsonstat_dense_values():
    frame = decode_jsonstat(sample_jsonstat())
    assert len(frame) == 8
    assert set(frame.columns) >= {
        "reporter",
        "product",
        "indicators",
        "time_period",
        "observation_value",
    }
    assert frame.loc[0, "observation_value"] == 1


def test_decode_jsonstat_rejects_invalid_shape():
    with pytest.raises(ValueError):
        decode_jsonstat({"value": [1]})
