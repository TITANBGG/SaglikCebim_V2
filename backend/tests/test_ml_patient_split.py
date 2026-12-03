import numpy as np
import pytest

from ml.patient_split import patient_group_split


def test_patient_group_split_keeps_patients_disjoint_and_is_deterministic():
    patient_ids = np.repeat(np.arange(20).astype(str), 3)

    train_indices, val_indices = patient_group_split(patient_ids, val_ratio=0.2)
    second_train_indices, second_val_indices = patient_group_split(
        patient_ids,
        val_ratio=0.2,
    )

    assert set(patient_ids[train_indices]).isdisjoint(patient_ids[val_indices])
    np.testing.assert_array_equal(train_indices, second_train_indices)
    np.testing.assert_array_equal(val_indices, second_val_indices)


@pytest.mark.parametrize(
    ("patient_ids", "val_ratio"),
    [
        (["p1", ""], 0.5),
        (["p1", "p2"], 0),
        (["p1", "p2"], 1),
    ],
)
def test_patient_group_split_rejects_invalid_input(patient_ids, val_ratio):
    with pytest.raises(ValueError):
        patient_group_split(patient_ids, val_ratio=val_ratio)
