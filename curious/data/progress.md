### Choose a goal by learning progress

For a new goals episode, extend step 1 of the goals routine with `{"events":[...],"progress":true}`. Use the same single call to `curiosity_goals` or `curious-loop goals`. The optional `cost` sets the minimum worthwhile improvement in Brier score (0.01–1). Keep the default 0.05 unless the host set a threshold in advance. Keep the mode and threshold fixed for the whole episode. Continue existing episodes under their original settings.

The first possible question comes after 192 distinct events. The policy compares older and newer forecasts on the same fresh batch and checks the target's own history. A question needs another 64 events for review. Report only material new `updates`. The `profile` explains selection and grants no authority to act. Never change settings after seeing results, collect extra observations or spend money for this routine.
