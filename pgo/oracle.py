"""Independent generator-level reference for the simplified FUH outcome.

This intentionally does not parse FHIR Encounter resources and does not call
measure.is_qualifying(). It derives follow-up events from the separate event
ledger that the synthetic generator retains in Episode.visits. A late event
for one episode can still qualify for another episode of the same patient.

This is an independent *synthetic software oracle*, not an adjudicated patient
reference standard or an official FUH-AD implementation.
"""
from __future__ import annotations

from datetime import timedelta

from .cohort import CONNECTED_HOLDERS, World


def semantic_truth(world: World):
    by_patient = {}
    for original in world.episodes:
        for item in original.visits:
            holder, offset, kind = item[:3]
            if kind not in {"qualifying", "late"}:
                continue
            on = original.discharge + timedelta(days=offset)
            by_patient.setdefault(original.patient_id, []).append((holder, on))

    lo, hi = 1, 30  # the stated FUH-inspired 30-day window, independently encoded
    connected = set(CONNECTED_HOLDERS)
    per_episode, reachable = {}, {}
    for e in world.episodes:
        hits = {holder for holder, on in by_patient.get(e.patient_id, ())
                if lo <= (on - e.discharge).days <= hi}
        per_episode[e.episode_id] = bool(hits)
        reachable[e.episode_id] = bool(hits.intersection(connected))
    return {
        "N": len(world.episodes),
        "met": sum(per_episode.values()),
        "met_reachable": sum(reachable.values()),
        "per_episode": per_episode,
        "per_episode_reachable": reachable,
    }
