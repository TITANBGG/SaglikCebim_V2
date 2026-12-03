"""ChestX-ray14 veri yollarını doğrulama.

Config `data/NIH_ChestXray14` klasörünü, `download_dataset.py` ve `prepare_cache.py` ise
`data/chestxray14` klasörünü kullanır. Yapılandırılan klasör yoksa bilinen diğer adı dener;
hiçbiri yoksa sessizce devam etmek yerine açık bir hata verir.
"""

import logging
import os

logger = logging.getLogger(__name__)

KNOWN_DIR_NAMES = ("NIH_ChestXray14", "chestxray14")
PATH_KEYS = ("image_list", "train_list", "test_list")


def _swap_root(path, old_root, new_root):
    rel = os.path.relpath(path, old_root)
    return os.path.join(new_root, rel)


def resolve_data_paths(data_cfg):
    """Gerekli dosyalar bulunan bir veri klasörü döndür; config sözlüğünü değiştirmez."""
    cfg = dict(data_cfg)
    data_dir = cfg["data_dir"]

    candidates = [data_dir]
    parent = os.path.dirname(os.path.normpath(data_dir))
    for name in KNOWN_DIR_NAMES:
        alt = os.path.join(parent, name)
        if os.path.normpath(alt) != os.path.normpath(data_dir):
            candidates.append(alt)

    for root in candidates:
        trial = dict(cfg)
        if root != data_dir:
            trial["data_dir"] = root
            for key in PATH_KEYS:
                if trial.get(key):
                    trial[key] = _swap_root(trial[key], data_dir, root)
        missing = [trial[key] for key in PATH_KEYS if trial.get(key) and not os.path.exists(trial[key])]
        if not missing:
            if root != data_dir:
                logger.warning(
                    "Config'teki veri klasörü bulunamadı (%s); %s kullanılıyor. "
                    "Kalıcı çözüm için config'teki yolları düzeltin.", data_dir, root,
                )
            return trial

    tried = ", ".join(os.path.abspath(c) for c in candidates)
    raise FileNotFoundError(
        "ChestX-ray14 dosyaları (Data_Entry_2017_v2020.csv, train_val_list.txt, test_list.txt) "
        f"bulunamadı. Denenen klasörler: {tried}. Config'teki data yollarını kontrol edin."
    )
