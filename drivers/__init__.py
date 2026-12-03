from .sim import SimDriver
from .taptap import TapTapDriver
from .showbox import ShowBoxDriver
from .wled import WledDriver
from .kulp import KulpDriver

KINDS = {
    "sim": SimDriver,
    "taptap": TapTapDriver,
    "showbox": ShowBoxDriver,
    "wled": WledDriver,
    "kulp": KulpDriver,
}


def make(cfg):
    cls = KINDS[cfg["kind"]]
    return cls(cfg["id"], cfg.get("name", cfg["id"]), cfg.get("channels", 6), cfg.get("opts", {}))
