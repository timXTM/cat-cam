"""Shared bird species display names for CatCam.

Keep internal species identifiers unchanged. These mappings are for display.
"""
import json

from catcam_bird_names import AIY_COMMON_NAMES

SCIENTIFIC_NAMES = {
    "northern cardinal": "Cardinalis cardinalis",
    "house finch": "Haemorhous mexicanus",
    "american goldfinch": "Spinus tristis",
    "house sparrow": "Passer domesticus",
    "blue jay": "Cyanocitta cristata",
    "mourning dove": "Zenaida macroura",
    "red-bellied woodpecker": "Melanerpes carolinus",
    "downy woodpecker": "Dryobates pubescens",
    "hairy woodpecker": "Leuconotopicus villosus",
    "white-breasted nuthatch": "Sitta carolinensis",
    "tufted titmouse": "Baeolophus bicolor",
    "black-capped chickadee": "Poecile atricapillus",
    "carolina chickadee": "Poecile carolinensis",
    "american robin": "Turdus migratorius",
    "european starling": "Sturnus vulgaris",
    "common grackle": "Quiscalus quiscula",
    "dark-eyed junco": "Junco hyemalis",
    "song sparrow": "Melospiza melodia",
    "chipping sparrow": "Spizella passerina",
    "red-winged blackbird": "Agelaius phoeniceus",
    "rose-breasted grosbeak": "Pheucticus ludovicianus",
    "indigo bunting": "Passerina cyanea",
    "gray catbird": "Dumetella carolinensis",
}


# Names curated above take precedence over the generated table.
_CURATED_BY_SCIENTIFIC = {
    scientific.casefold(): common.capitalize()
    for common, scientific in SCIENTIFIC_NAMES.items()
}
_CURATED_COMMON = set(SCIENTIFIC_NAMES)
_AIY_BY_SCIENTIFIC = {k.casefold(): v for k, v in AIY_COMMON_NAMES.items()}
for _scientific, _common in AIY_COMMON_NAMES.items():
    SCIENTIFIC_NAMES.setdefault(_common.casefold(), _scientific)


# Non-bird animals a person can pick when reviewing an "Other animal" burst.
# Stored by common name like the birds; shown as Common name (Scientific name).
ANIMAL_SPECIES = {
    "eastern gray squirrel": "Sciurus carolinensis",
    "fox squirrel": "Sciurus niger",
    "american red squirrel": "Tamiasciurus hudsonicus",
    "southern flying squirrel": "Glaucomys volans",
    "eastern chipmunk": "Tamias striatus",
}
SCIENTIFIC_NAMES.update(ANIMAL_SPECIES)


def animal_names():
    """Animal common names in the same sentence case as the bird catalog."""
    return sorted(name.capitalize() for name in ANIMAL_SPECIES)


def is_animal_species(name):
    return bool(name) and str(name).strip().casefold() in ANIMAL_SPECIES


def title_name(name):
    """Capitalize each word of a common name (hyphenated parts unchanged)."""
    return " ".join(word[:1].upper() + word[1:] for word in name.split())


def common_name_for(scientific_name):
    """Return the common name used to group a scientific name, or None."""
    if not scientific_name:
        return None
    key = str(scientific_name).strip().casefold()
    if key in _CURATED_BY_SCIENTIFIC:
        return _CURATED_BY_SCIENTIFIC[key]
    common = _AIY_BY_SCIENTIFIC.get(key)
    if common and common.casefold() in _CURATED_COMMON:
        return common.capitalize()
    return common


def format_species_name(common_name, scientific_name=None):
    """Display Common Name (Scientific name), when available."""
    if not common_name:
        return ""

    common_name = str(common_name).strip()
    scientific_name = (
        scientific_name
        or SCIENTIFIC_NAMES.get(common_name.casefold())
    )

    if scientific_name and scientific_name.casefold() != common_name.casefold():
        return f"{title_name(common_name)} ({scientific_name})"

    return common_name


def javascript():
    """Browser-side formatter, built from the same tables as Python."""
    return """/* Shared CatCam species-name formatting. */
window.catcamSpeciesNames = %s;

window.formatCatcamSpecies = function(name) {
  if (!name) return '';
  const common = String(name).trim();
  const scientific = window.catcamSpeciesNames[common.toLowerCase()];
  if (!scientific) return common;
  const title = common.split(/\\s+/).map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ');
  return `${title} (${scientific})`;
};
""" % json.dumps(SCIENTIFIC_NAMES, separators=(",", ":"))
