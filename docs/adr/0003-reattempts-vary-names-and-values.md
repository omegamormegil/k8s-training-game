---
status: accepted
---

# A Reattempt varies an Exercise's names and key values, so a command replayed from history doesn't pass

A Reattempt resets an Exercise so the learner can try for Mastered, but the command that passed last time is still in their terminal history: `Ctrl-R` and Enter replays it, and the Reattempt passes without the learner recalling anything. So an Exercise may list **Variants**: complete sets of values, such as `{name: web, image: nginx:1.25, replicas: 3}` and `{name: shop, image: nginx:1.27, replicas: 4}`. Its prompt, hints, setup, cleanup and checks refer to the values as `{{name}}` placeholders. The first Attempt plays the first Variant, written to read as the Exercise did before. Each Reattempt plays the next Variant in order, wrapping round to the first, so it always differs from the last one and every Variant gets played. The Variant is saved with the Attempt, so leaving and reopening keeps it, and an Exercise reset (`r`) keeps it too. A Reattempt's cleanup runs with the previous Attempt's Variant, so the old objects are removed by their own names.

A Variant should change what the learner must get right, not only the object's name: the image tag, the replica count, the port, the label. Renaming alone is a one-word edit of the old command in `Ctrl-R`. Changing what the command has to do sends the learner back to the prompt. An Exercise without Variants behaves as before, so Exercises are converted a few at a time.

Variants are whole sets of values, not options chosen per value, so the author keeps related values together: the image a rolling update starts from and the one it moves to, or a Service's port and the Pod's. `{{name}}` is the placeholder because `<name>` already marks the blanks in Partial-answer hints and `$(…)` is shell. The content tests reject a placeholder no Variant defines, which also catches a stray kubectl go-template `{{end}}`.

## Considered Options

- **Clearing the terminal's history.** Rejected: the game doesn't own the learner's shell, which runs in a separate terminal and keeps history its own way in bash, zsh and WSL. Clearing it would destroy history that has nothing to do with the game. And the real CKA terminal keeps history, so searching it is a skill worth practising.
- **Options per value, mixed into Variants.** Rejected: more combinations, but the author can't keep related values coherent.
- **A random Variant on each Reattempt.** Rejected: it can bounce between two Variants, and is harder to test than the next in order.
- **Varying only names.** Rejected as too weak on its own (see above), though for some Exercises a name is the only thing that can vary.
- **Varying on every Exercise reset (`r`) too.** Not done: resetting mid-Attempt and replaying history doesn't inflate a Completion level, and a stable Variant within an Attempt keeps hints and the prompt consistent while the learner works.
