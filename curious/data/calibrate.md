### Use historical repeatability in the trail routine

Extend step 1 of the trail routine only when the host supplied a separate earlier calibration cohort. In that case the first turn is `{"calibration":[...]}` and all subsequent turns follow the usual trail format. Include this turn in the same single call and the same size limits. Keep all earlier turns, IDs and dismissals unchanged.

Use only verified, non-sensitive observations already paired by the host before seeing the outcomes. Adjacent records within each pair must repeat the same case under identical conditions with separate IDs. Never invent, select, reorder or reuse pairs. Skip the call if supplied history is incomplete, invalid, highly skewed or no longer comparable. With no calibration cohort, use ordinary trail.

On `quiet` or `dismissed`, stop without mentioning the map. A calibrated `p_true` estimates a fresh result at those exact settings under a symmetric repeat model. It says nothing about the probability that a rule is correct. A null weight is intentional. Do not infer causes, take new actions or collect extra examples.
