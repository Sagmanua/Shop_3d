"""Available accessories and keyboard selection state."""
from pathlib import Path

from rendering import Asset

ASSETS = Path(__file__).resolve().parent / "assets"
STYLES = {
    "glasses": [
        ("Original 3D", "sunglasses.npz", None),
        ("Rose Cat-Eye 3D", "cat-eye.npz", None),
        ("Blue Sport 3D", "sport.npz", None),
        ("Classic Frames", "glasses.png", (0.5, 0.49)),
    ],
    "hat": [
        ("Blue Cap", "hat.png", None),
        ("Gem Tiara", "tiara.png", (0.5, 0.89)),
        ("Emerald Circlet", "circlet.png", (0.5, 0.56)),
        ("Teal Feather Fan", "teal-feather-fan.png", (0.5, 0.9)),
        ("Rose Side Plume", "rose-side-plume.png", (0.5, 0.9)),
        ("Black REAL Cap 3D", "black-baseball-cap.npz", None),
        ("Ribbed Beanie 3D", "ribbed-beanie.npz", None),
        ("Navy Deck Cap 3D", "navy-deck-cap.npz", None),
    ],
    "jewelry": [
        ("Gold Hoops", "hoop.png", (0.5, 0.095)),
        ("Rose Drops", "drop.png", (0.5, 0.095)),
    ],
}
CYCLE_KEYS = {"g": "glasses", "h": "hat", "j": "jewelry"}
PRESETS = {"0": (), "1": ("glasses",), "2": ("hat",), "3": ("glasses", "hat")}


class Wardrobe:
    def __init__(self, args):
        self.items = {}
        for category, styles in STYLES.items():
            self.items[category] = [
                (label, Asset(ASSETS / filename, anchor or getattr(args, f"{category}_anchor")))
                for label, filename, anchor in styles
            ]
            if category != "jewelry":
                path = getattr(args, category)
                if path is not None:
                    asset = Asset(path, getattr(args, f"{category}_anchor"))
                    self.items[category].insert(0, ("Custom", asset))
        self.index = dict.fromkeys(self.items, 0)
        self.enabled = {"glasses"}

    def select(self, key):
        if key in PRESETS:
            self.enabled = set(PRESETS[key])
        elif key == "4":
            self.enabled.symmetric_difference_update({"jewelry"})
        elif key in CYCLE_KEYS:
            category = CYCLE_KEYS[key]
            if category not in self.enabled:
                self.enabled.add(category)
            elif self.index[category] == len(self.items[category]) - 1:
                self.enabled.remove(category)
                self.index[category] = 0
            else:
                self.index[category] += 1

    def label(self, category):
        if category in self.enabled:
            return self.items[category][self.index[category]][0]
        return "Off"

    def active(self):
        for category, items in self.items.items():
            if category in self.enabled:
                yield category, items[self.index[category]][1]
