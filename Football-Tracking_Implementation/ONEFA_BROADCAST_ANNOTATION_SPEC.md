# Reliable per-frame annotations for ONEFA broadcast play clips

Status: Draft for testing-interface confirmation. Publication pending project issue-tracker setup. Intended triage label: `ready-for-agent`.

## Problem Statement

ONEFA broadcast clips currently produce missed players, especially around the line of scrimmage and during overlap, unreliable apparent team separation, and trajectories that sometimes persist across camera cuts. The user needs trustworthy annotations on unseen ONEFA games as inputs to a later field-coordinate system. Position labels and tactical interpretation are not needed.

The repository documents a generic COCO RF-DETR Small checkpoint, not a football detector trained on ALL-22. The surrounding pipeline has ALL-22-oriented examples. The actual checkpoint used in each experiment must be identified by hash.

## Solution

Prepare a reviewed broadcast dataset, fine-tune player detection, and validate the complete offline annotation pipeline on held-out games. For each play clip, export per-frame image-space player boxes and positions, shot-local stable identities, and play-local anonymous team labels. Distinguish observed detections from occlusion predictions. Exclude officials and sideline players, stop positions at field or frame exits, and restart tracking at hard cuts while retaining continuity through camera pans and zoom where evidence supports it.

## User Stories

1. As an analyst, I want to process a recorded play clip, so that I can inspect its players without live-processing constraints.
2. As an analyst, I want boxes around visible on-field players, so that crowded linemen are included.
3. As an analyst, I want partially occluded players detected, so that overlap does not routinely erase participants.
4. As an analyst, I want officials excluded, so that referee movement does not contaminate player data.
5. As an analyst, I want sideline players excluded, so that substitutes do not enter play trajectories.
6. As an analyst, I want a player’s positions to stop at the field boundary, so that only on-field movement is recorded.
7. As an analyst, I want positions to stop when a player leaves the frame, so that offscreen movement is not invented.
8. As an analyst, I want image coordinates for each eligible player in each frame, so that a later system can map those observations to the field.
9. As an analyst, I want bounding boxes alongside representative positions, so that downstream consumers retain the visual extent of each player.
10. As an analyst, I want stable player IDs within a shot, so that observations form usable trajectories.
11. As an analyst, I want continuity during pan and zoom, so that camera motion does not unnecessarily fragment identities.
12. As an analyst, I want tracks restarted at hard cuts, so that unrelated camera views are not joined.
13. As an analyst, I want short occlusions bridged by prediction, so that one player passing behind another does not immediately end a track.
14. As an analyst, I want predictions explicitly marked, so that estimates cannot be mistaken for observations.
15. As an analyst, I want uncertain tracks to remain unresolved, so that unsupported identities are not presented as reliable.
16. As an analyst, I want automatic team separation, so that manual jersey setup is not required for each clip.
17. As an analyst, I want team_0 and team_1 labels consistent within a play, so that opposing uniforms remain distinguishable.
18. As an analyst, I want unknown team labels when evidence is insufficient, so that ambiguous players are not forced into the wrong team.
19. As an analyst, I want clear later views to inform earlier team assignments, so that offline processing can reduce uncertainty.
20. As an analyst, I want distinct preview colors for the two teams and unknown, so that rendering reflects the exported labels.
21. As a dataset reviewer, I want boxes, identities, teams, visibility, and cuts in a consistent annotation workflow, so that one reviewed dataset supports the pipeline.
22. As a dataset reviewer, I want fully hidden locations left unannotated, so that guessed positions do not become training truth.
23. As a model maintainer, I want representative footage from multiple games, so that the detector learns broadcast conditions.
24. As a model maintainer, I want whole games held out, so that neighboring frames cannot inflate generalization results.
25. As a model maintainer, I want baseline and candidate results on identical evaluation footage, so that improvements are measurable.
26. As a model maintainer, I want crowding, identity, team, and exclusion errors reported separately, so that aggregate detection scores do not conceal failures.
27. As a model maintainer, I want checkpoint and dataset provenance recorded, so that experiments can be reproduced.

## Implementation Decisions

- Reuse the existing offline pipeline, detector and tracker adapters, observation contract, reviewed annotation interchange, exports, evaluation, and run manifests. Keep BoT-SORT as the default unless comparative evidence justifies changing it.
- Fine-tune the pretrained RF-DETR Small detector on representative ONEFA broadcasts. Team assignment, tracking, prediction, and shot detection remain distinct pipeline responsibilities; detector fine-tuning alone does not train those behaviors.
- Preserve the existing native-frame and timestamp mapping. Export frame identifier, timestamp, shot identifier, player identifier, box, representative image position, team, and observation/prediction status. Version any required schema extension and retain deterministic exports.
- Specify image dimensions, box convention, coordinate origin, and pixel units in the export contract. Use bottom-center of the box as the initial representative position; it is an image-space proxy, not a guaranteed anatomical ground-contact point.
- Team labels are team_0, team_1, and unknown. Their numbering is arbitrary per play and must be consistent within that play. They do not imply offense/defense or university identity.
- Do not train globally fixed team_0/team_1 detector categories. Use clip-local appearance evidence across frames, with abstention when evidence remains weak. Manual team setup is not required.
- Only on-field players enter the final player annotations. Include reviewed examples of officials and sideline players in training and evaluation. Explicit auxiliary classes versus contextual filtering is an implementation choice to evaluate, not an already-approved requirement for three classes.
- Field membership requires scene context. Implement or reuse an image-space eligibility mechanism without requiring the later field-coordinate network. Do not assume a player crop alone establishes field membership.
- Stop exported trajectory positions when an active player leaves the field or image. No offscreen or out-of-bounds extrapolation is included. Internal identity retention may support a later reliable reacquisition, without emitting positions during the gap.
- Predict for temporary in-frame occlusion by another player, marking every predicted position. Bound predictions by uncertainty rather than extending them indefinitely. When the system cannot distinguish occlusion from exit, abstain rather than manufacture observations.
- Hard cuts create new shot-local tracks and clear visual trails. Pan and zoom do not independently trigger resets. Cross-cut player identity matching is not required; team numbering remains play-local.
- Per-frame positions and IDs are the trajectory contract. Historical raw pixel trails are not field-space paths; camera-compensated trail rendering is not a required deliverable.
- Review boxes, track identities, team membership, visibility, field/frame eligibility, and cut boundaries. Store no invented box for a fully hidden player. Preserve recoverable identity across occlusion without claiming an observed position.
- Split by source game before frame sampling. Preserve source provenance and keep training, validation, and final-test games disjoint. Include unfamiliar uniforms and broadcast conditions where available.
- Use sparse diverse frames for detector training and densely reviewed sequences for temporal evaluation. Dataset size and training hyperparameters follow a pilot and available compute; no fixed count or accuracy promise was agreed.
- Export detector-compatible training data from the reviewed annotations. Configure fine-tuning against the pinned package version, choose checkpoints using validation data, and keep final-test data out of selection and tuning.
- Record checkpoint hashes, dataset versions, splits, class mapping, settings, and evaluation artifacts. Keep footage and bulky checkpoints out of Git. Heavy inference/training dependencies remain optional.

## Testing Decisions

- Proposed primary seam, pending user confirmation: invoke the existing play-clip pipeline and inspect its public observation exports, annotated preview, shot boundaries, and evaluation artifacts. Prefer this existing end-to-end seam over new internal test interfaces.
- Test externally visible behavior rather than algorithm internals: eligible rows, coordinates, stable IDs, team labels, statuses, cut resets, and absence of positions after exits.
- Reuse existing CLI/export tests and reviewed-reference evaluation. Existing prior art covers shot-boundary trail resets, observation contracts, pixel trajectories, deterministic exports, identity swaps and gaps, team accuracy/coverage, source timestamps, and promotion gates.
- Use small deterministic fixtures through existing detector/tracker interfaces for contract regressions. These establish software behavior only and must not be presented as evidence of learned accuracy.
- Use reviewed real ONEFA clips to evaluate the actual detector, tracker, team assignment, cut handling, and field/frame eligibility together. Compare the baseline and candidate using the same evaluation scope.
- Report player detection precision/recall and localization quality, with separate crowded/occluded slices; official and sideline false positives; identity switches/fragmentation and available IDF1/HOTA metrics; and team accuracy plus known-label coverage.
- Score anonymous teams after a single consistent permutation per play, not independent relabeling per frame. Report unknown assignments separately so abstention cannot inflate apparent accuracy.
- Include hard cuts, smooth pan/zoom, overlap and reappearance, frame exits, and active players crossing the sideline. Confirm predictions never appear as observations and stop at known exits/cuts.
- For fully occluded frames without ground-truth positions, evaluate identity recovery and prediction status rather than inventing position-error measurements.
- Use validation to establish explicit promotion criteria before final-test evaluation. No numerical reliability threshold has been agreed; report unresolved gates honestly and do not declare deployment readiness from a successful training run alone.

## Out of Scope

- Field homography, top-down coordinates, and training the future field-mapping network.
- Position/role labels, offense/defense inference, named teams, formation recognition, and tactical interpretation.
- Ball detection and possession analysis.
- Cross-shot or cross-play player re-identification and global team numbering.
- Offscreen or out-of-bounds trajectories and unbounded occlusion prediction.
- Live-stream latency guarantees, full-game play segmentation, and mandatory manual team setup.
- Guaranteed detection of every player under every visibility condition.

## Further Notes

- Code inspection found default team labels currently share a fallback preview color. This can look like a classification collapse; inspect exported labels and fix rendering separately from assessing team inference.
- Tracker and trail resets already exist at shot boundaries. Reproduce failures and evaluate cut detection rather than assume reset behavior must be introduced from scratch.
- Current historical pixel trails mix camera movement with player movement. Per-frame image coordinates are intentionally the deliverable for the future field-mapping stage.
- Before training, inventory available licensed footage, annotation capacity, compute, and the pinned training API. These are execution prerequisites, not reasons to change the agreed product scope.
- No training, implementation change, or issue publication was performed while drafting this specification.
