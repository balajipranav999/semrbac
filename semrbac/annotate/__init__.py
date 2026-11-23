"""
================================================================================
semrbac.annotate  -  role annotator

Role-quality scores for an existing role catalogue: cohesion, purpose
alignment, HIGH / MID / LOW tiers and review flags. Works on any catalogue with
(role, permission, description) rows; role descriptions and user data are
optional.

  scores.py      the scores, tiers and flags (annotate_catalogue, summarise)
  config.py      settings (Config), the runs (RUNS) and own_catalogue()
  __main__.py    command line; saves results to outputs/annotate/<run name>/

    python -m semrbac.annotate --run azure aws

See semrbac/annotate/README.md.
================================================================================
"""

from semrbac.annotate.config import DEFAULT_RUN, RUNS, TIER_METHODS, Config, own_catalogue
from semrbac.annotate.scores import (TIERS, annotate_catalogue, flags_for, purpose_alignment, role_cohesion,
                                     summarise, tier_cutoffs, to_tier)

__all__ = ["Config", "RUNS", "DEFAULT_RUN", "TIERS", "TIER_METHODS", "own_catalogue", "annotate_catalogue",
           "summarise", "role_cohesion", "purpose_alignment", "tier_cutoffs", "to_tier", "flags_for"]
