---
status: proposed
---

# A Reattempt varies an Exercise's names and key values, so a command replayed from history doesn't pass

A Reattempt resets an Exercise so the learner can try for Mastered, but the command that passed last time is still in their terminal history: `Ctrl-R` and Enter replays it, and the Reattempt passes without the learner recalling anything. So an Exercise may declare **variables**, each with a list of options. Its prompt, hints, setup, cleanup and checks refer to them as placeholders (such as `{name}`). Together, one choice per variable is a **Variant**. The first Attempt uses each variable's first option, so the content reads as it does today. Every Reattempt switches to a different Variant, and the chosen Variant is saved with the Attempt, so leaving and reopening an Exercise keeps it. A Reattempt's cleanup runs with the previous Attempt's Variant, so the old objects are removed by their own names.

A variable should cover what the learner must get right, not only the object's name: the image tag, the replica count, the port, the label. Renaming alone is a one-word edit of the old command in `Ctrl-R`. Changing what the command has to do sends the learner back to the prompt. An Exercise without variables behaves as before, so Exercises are converted a few at a time.

## Considered Options

- **Clearing the terminal's history.** Rejected: the game doesn't own the learner's shell, which runs in a separate terminal and keeps history its own way in bash, zsh and WSL. Clearing it would destroy history that has nothing to do with the game. And the real CKA terminal keeps history, so searching it is a skill worth practising.
- **Varying only names.** Rejected as too weak on its own (see above), though for some Exercises a name is the only thing that can vary.
- **Varying on every Exercise reset (`r`) too.** Not done: resetting mid-Attempt and replaying history doesn't inflate a Completion level, and a stable Variant within an Attempt keeps hints and the prompt consistent while the learner works.
