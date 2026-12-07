import pytest

from resume_api.items import build_items, items_to_resume, partition_key


def test_round_trip_preserves_document_and_order(resume):
    items = build_items("r1", resume)
    assert items_to_resume(list(reversed(items))) == resume      # input order must not matter


def test_key_design(resume):
    items = build_items("r1", resume)
    assert {i["pk"] for i in items} == {partition_key("r1")}
    sort_keys = [i["sk"] for i in items]
    assert len(sort_keys) == len(set(sort_keys))                 # (pk, sk) is unique
    assert "PERSONAL" in sort_keys and "EXPERIENCE#001#elyx-digital-pvt-ltd" in sort_keys
    assert sum(k.startswith("SKILL#") for k in sort_keys) == len(resume["skills"])


@pytest.mark.parametrize("broken", [
    {"personal": {}},                                                    # no name
    {"personal": {"name": "x"}, "experience": "nope"},                   # wrong type
])
def test_validation_rejects_bad_documents(broken):
    with pytest.raises(ValueError):
        build_items("r1", broken)


def test_entry_without_label_is_rejected(resume):
    resume["projects"].append({"description": "no name"})
    with pytest.raises(ValueError, match="projects"):
        build_items("r1", resume)
