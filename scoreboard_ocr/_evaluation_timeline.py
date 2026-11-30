"""Compare labels and transitions on two aligned timelines."""

from collections import defaultdict, deque
from statistics import fmean

Interval = tuple[float, float, str]
Transition = tuple[str, str, float]


def _coalesce(intervals: list[Interval]) -> list[Interval]:
    merged: list[Interval] = []
    for start, end, label in intervals:
        if merged and merged[-1][2] == label:
            merged[-1] = (merged[-1][0], end, label)
        else:
            merged.append((start, end, label))
    return merged


def _boundaries(intervals: list[Interval]) -> list[Transition]:
    return [(previous[2], label, start)
            for previous, (start, _, label) in zip(intervals, intervals[1:])]


def _event(transition: Transition) -> dict[str, str | float]:
    before, after, time = transition
    return {"from": before, "to": after, "time_s": time}


def _transitions(
    reference: list[Interval], observed: list[Interval], tolerance: float,
) -> dict[str, object]:
    expected = _boundaries(reference)
    detected = _boundaries(observed)
    by_direction: dict[tuple[str, str], deque[Transition]] = defaultdict(deque)
    for transition in detected:
        before, after, _ = transition
        by_direction[before, after].append(transition)

    used = set()
    matched = []
    missed = []
    errors = []
    for before, after, time in expected:
        candidates = by_direction[before, after]
        while candidates and candidates[0][2] - time < -tolerance:
            candidates.popleft()
        if not candidates or candidates[0][2] - time > tolerance:
            missed.append(_event((before, after, time)))
            continue
        candidate = candidates.popleft()
        used.add(candidate)
        observed_time = candidate[2]
        error = observed_time - time
        errors.append(abs(error))
        matched.append({"from": before, "to": after, "reference_time_s": time,
                        "observed_time_s": observed_time, "error_s": error})

    return {
        "reference_count": len(expected),
        "observed_count": len(detected),
        "matched": matched,
        "missed": missed,
        "unexpected": [_event(event) for event in detected if event not in used],
        "mean_absolute_error_s": fmean(errors) if errors else None,
    }


def _overlap_events(intervals: list[Interval], matches: list[int]) -> list[dict[str, object]]:
    return [{"start_s": start, "end_s": end, "label": label, "matching_intervals": count}
            for (start, end, label), count in zip(intervals, matches) if count > 1]


def compare_timeline(
    reference: list[Interval], observed: list[Interval], tolerance_s: float,
) -> dict[str, object]:
    """Compare timelines partitioning the same half-open scope."""
    reference = _coalesce(reference)
    observed = _coalesce(observed)
    confusion: dict[str, dict[str, float]] = {}
    reference_matches = [0] * len(reference)
    observed_matches = [0] * len(observed)
    i = j = 0
    while i < len(reference) and j < len(observed):
        start, end, expected = reference[i]
        observed_start, observed_end, label = observed[j]
        overlap = min(end, observed_end) - max(start, observed_start)
        if overlap > 0:
            estimates = confusion.setdefault(expected, {})
            estimates[label] = estimates.get(label, 0) + overlap
            if expected == label:
                reference_matches[i] += 1
                observed_matches[j] += 1
        if end <= observed_end:
            i += 1
        if observed_end <= end:
            j += 1

    return {
        "duration_s": reference[-1][1] - reference[0][0] if reference else 0,
        "confusion_s": confusion,
        "transitions": _transitions(reference, observed, tolerance_s),
        "fragmentations": _overlap_events(reference, reference_matches),
        "fusions": _overlap_events(observed, observed_matches),
    }
