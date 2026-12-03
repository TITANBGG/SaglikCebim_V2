"""ml/data_paths ve dataset: yanlış veri yolu sessizce test sızıntısına yol açmamalı."""
import sys
from pathlib import Path

import pytest

pytest.importorskip("pandas")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ml"))

from data_paths import resolve_data_paths  # noqa: E402


def _make_dataset_dir(root: Path):
    root.mkdir(parents=True)
    (root / "Data_Entry_2017_v2020.csv").write_text("Image Index,Finding Labels,Patient ID\na.png,No Finding,1\n")
    (root / "train_val_list.txt").write_text("a.png\n")
    (root / "test_list.txt").write_text("")


def _cfg(root: Path):
    return {
        "data_dir": str(root),
        "image_list": str(root / "Data_Entry_2017_v2020.csv"),
        "train_list": str(root / "train_val_list.txt"),
        "test_list": str(root / "test_list.txt"),
    }


def test_configured_dir_is_used_when_present(tmp_path):
    root = tmp_path / "NIH_ChestXray14"
    _make_dataset_dir(root)
    assert resolve_data_paths(_cfg(root))["data_dir"] == str(root)


def test_falls_back_to_downloader_folder_name(tmp_path):
    _make_dataset_dir(tmp_path / "chestxray14")
    resolved = resolve_data_paths(_cfg(tmp_path / "NIH_ChestXray14"))
    assert resolved["data_dir"].endswith("chestxray14")
    assert Path(resolved["test_list"]).exists()


def test_missing_data_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        resolve_data_paths(_cfg(tmp_path / "NIH_ChestXray14"))


def test_dataset_refuses_missing_image_list(tmp_path):
    from dataset import ChestXrayDataset

    root = tmp_path / "NIH_ChestXray14"
    _make_dataset_dir(root)
    with pytest.raises(FileNotFoundError):
        ChestXrayDataset(csv_path=str(root / "Data_Entry_2017_v2020.csv"), image_dir=str(root),
                         image_list_path=str(root / "yok.txt"))
