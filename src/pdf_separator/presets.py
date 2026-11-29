"""Calibrated detection presets and parameter definitions."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DetectionSettings:
    """Calibrated thresholds for deciding whether a page contains meaningful color."""

    saturation_threshold: float = 0.24  # 0.06 .. 0.80 (aligned with 50-bin histogram)
    min_chroma: int = 20  # 8 .. 68 out of 255 (aligned with 64-bin histogram)
    color_fraction_threshold: float = 0.0010  # 0.0001 (0.01%) .. 0.0150 (1.50%)


@dataclass(frozen=True)
class SensitivityPreset:
    """User-friendly preset wrapping calibrated detection thresholds."""

    key: str
    label: str
    short_desc: str
    settings: DetectionSettings


PRESETS: tuple[SensitivityPreset, ...] = (
    SensitivityPreset(
        key="low",
        label="Low",
        short_desc="Finds fewer pages. Ignores small color details and pale tints.",
        settings=DetectionSettings(
            saturation_threshold=0.44,
            min_chroma=36,
            color_fraction_threshold=0.0035,
        ),
    ),
    SensitivityPreset(
        key="balanced",
        label="Balanced",
        short_desc="Good for charts, photos, and colored headings.",
        settings=DetectionSettings(
            saturation_threshold=0.24,
            min_chroma=20,
            color_fraction_threshold=0.0010,
        ),
    ),
    SensitivityPreset(
        key="high",
        label="High",
        short_desc="Finds more pages, including small links and pale tints.",
        settings=DetectionSettings(
            saturation_threshold=0.14,
            min_chroma=12,
            color_fraction_threshold=0.0001,
        ),
    ),
)

PRESET_BY_KEY: dict[str, SensitivityPreset] = {p.key: p for p in PRESETS}
# Backwards-compatible CLI alias ("strict" -> "low")
PRESET_ALIASES: dict[str, str] = {"strict": "low"}


SATURATION_STEPS: tuple[float, ...] = (
    0.06,
    0.10,
    0.14,
    0.18,
    0.24,
    0.30,
    0.36,
    0.44,
    0.52,
    0.60,
    0.70,
    0.80,
)

CHROMA_STEPS: tuple[int, ...] = (
    8,
    12,
    16,
    20,
    24,
    28,
    32,
    36,
    44,
    52,
    60,
    68,
)

FRACTION_STEPS: tuple[float, ...] = (
    0.0001,
    0.0002,
    0.0003,
    0.0005,
    0.0010,
    0.0015,
    0.0025,
    0.0035,
    0.0050,
    0.0075,
    0.0100,
    0.0150,
)


def resolve_preset(key: str) -> SensitivityPreset:
    canonical = PRESET_ALIASES.get(key.lower(), key.lower())
    return PRESET_BY_KEY[canonical]


def match_preset_key(settings: DetectionSettings) -> str:
    """Return matching preset key ('low', 'balanced', 'high') or 'custom'."""
    for preset in PRESETS:
        s = preset.settings
        if (
            abs(s.saturation_threshold - settings.saturation_threshold) < 1e-6
            and s.min_chroma == settings.min_chroma
            and abs(s.color_fraction_threshold - settings.color_fraction_threshold) < 1e-7
        ):
            return preset.key
    return "custom"
