"""Patient-level train/validation splitting for NIH ChestX-ray14."""

import numpy as np
from sklearn.model_selection import GroupShuffleSplit


def patient_group_split(patient_ids, val_ratio=0.15, random_state=42):
    """Return row indices for a deterministic split with disjoint patients."""
    patient_ids = np.asarray(patient_ids, dtype=str)
    if patient_ids.ndim != 1 or len(patient_ids) < 2:
        raise ValueError("At least two patient IDs are required for splitting.")
    if np.any(np.char.strip(patient_ids) == ""):
        raise ValueError("Patient IDs must be present for every image.")
    if not 0 < val_ratio < 1:
        raise ValueError("val_ratio must be greater than 0 and less than 1.")

    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=val_ratio,
        random_state=random_state,
    )
    train_indices, val_indices = next(
        splitter.split(np.zeros(len(patient_ids)), groups=patient_ids)
    )

    train_patients = set(patient_ids[train_indices])
    val_patients = set(patient_ids[val_indices])
    if train_patients & val_patients:
        raise RuntimeError("Patient-level split produced overlapping patients.")

    return train_indices, val_indices
