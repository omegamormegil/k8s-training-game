# k8s-quest

A terminal game that builds mastery of Kubernetes competencies through hands-on Exercises graded against a real cluster.

_Avoid_: kubectl dojo (former name), k8s-learning-game, k8s-training-game (folder and repo names, not the product)

## Curriculum

**Track**:
A curriculum the learner works through, such as CKA or CKAD. A Track may follow a certification exam or target a skill area that isn't an exam, such as troubleshooting. Every Track is made of Domains.
_Avoid_: Exam (as the name of the unit), course

**Domain**:
A category of competencies within a Track, such as "Troubleshooting" or "Storage".
_Avoid_: Module, section

**Exam weight**:
The share of a certification exam's score that a Domain accounts for. Only Tracks that follow an exam have exam weights.

**Competency**:
A specific skill within a Domain that the learner is expected to master, such as "Manage role based access control (RBAC)".
_Avoid_: Objective, topic

**Exercise**:
One concrete piece of work the learner does against the live cluster, graded by inspecting the cluster's state afterwards.
_Avoid_: Task, step, challenge

## Hints

**Hint ladder**:
The fixed sequence of four Hint levels every Exercise reveals one at a time, from least to most help.

**Concept** (Hint level 1):
What the mechanism is and why it exists, with no syntax.

**Discovery nudge** (Hint level 2):
A pointer to where the learner can find the answer themselves, such as `kubectl <cmd> --help` or `kubectl explain`.

**Partial answer** (Hint level 3):
The command or manifest with key values blanked out.

**Full answer** (Hint level 4):
The exact command or manifest that completes the Exercise.

## Progress

**Progress**:
The record of which Exercises a learner has completed. It persists between sessions until the learner resets it.

**Completion level**:
How well the learner has done an Exercise: Not completed, Assisted, or Mastered. The learner keeps the best level they have reached.

**Assisted**:
The Completion level of an Exercise the learner has passed, but only after revealing at least one hint. Records the highest Hint level revealed.
_Avoid_: Completed with hints, partial

**Mastery**:
An Exercise is mastered when the learner has passed it without revealing any hints. A Competency, a Domain or a Track is mastered when every one of its Exercises is mastered.

**Reattempt**:
Doing a completed Exercise again from its starting state, to try for a better Completion level. The best Completion level so far is kept.
_Avoid_: Retry, redo

**Variant**:
One complete set of the values an Exercise can vary, such as the name, image and replica count of the Deployment it asks for. The first Attempt plays the Exercise's first Variant and each Reattempt plays the next, so a command remembered from the last Attempt no longer passes as it is.
_Avoid_: version, scenario

**Exercise reset**:
Returning one Exercise's cluster resources to their starting state. The Exercise's Completion level is kept.

**Track reset**:
Returning a whole Track to its starting state: every Exercise in it is reset and the Track's Progress is cleared, so the learner can start the Track over.

**Full reset**:
Clearing the learner's Progress in every Track. Feedback is kept.

**Feedback**:
The learner's optional note on an Exercise: a one-line comment with an optional rating from 1 to 5, recorded with the Exercise, its Track and Competency, its current Attempt and the game version. It is appended to a local file for the maintainer to collect, never interrupts play, and is never read back by the game. Feedback on Reward Scenes and Launch teasers isn't collected.
_Avoid_: review (that's the Review screen), report, rating (only one part of it)

## Rewards

**Reward**:
The Scene played when the learner passes an Exercise, shown with the Ending their Reward level earned.
_Avoid_: celebration (reserved for Milestone celebrations), prize

**Story**:
The one ordered sequence of Scenes shared by every Track. It moves forward a Chapter each time the learner completes an Exercise for the first time.
_Avoid_: campaign, plot

**Chapter**:
A Scene's place in the Story. The learner's nth first-time completion plays Chapter n, and that Exercise keeps its Chapter, so a Reattempt replays the same Scene with the new Ending.

**Scene**:
A short pixel-art story, such as a wizard casting a spell or an away team beaming down. Characters move around within it. A Chapter of the Story has one Ending for each Reward level; a Scene in a Pool has none.
_Avoid_: animation (as the name of the unit), clip

**Cast**:
The recurring characters of the Story, such as the wizard, the crew and the skeleton. Each is introduced in one Scene, and later Scenes bring them together.

**Cast member**:
One character of the Cast, such as the Wizard or Goo. It is drawn once and looks the same in every Scene it appears in.
_Avoid_: character (for a recurring one), actor, sprite

**Pose**:
One drawing of a Cast member, such as standing, blinking or coughing, that a Scene places on its canvas.
_Avoid_: frame (a frame is a whole picture of the Scene), sprite

**Ending**:
How a Scene in the Story turns out. Every Scene in the Story has three: a **Big success**, a **Moderate success** and a **Poor outcome**, each clearly different from the others.

**Reward level**:
Which Ending the learner's pass earns, set by how many hints they revealed: none (Mastered) earns the Big success, one or two earn the Moderate success, and three or four (up to the Full answer) earn the Poor outcome.

**Caption**:
One optional line of text shown under a Scene in the Story, for what the art alone can't make clear, such as "Restarts: 3" under a crash-looping gremlin. A Scene has one Caption for every Ending or one per Ending; most Scenes have none.
_Avoid_: subtitle, label

**Milestone celebration**:
A longer Scene played, after the Exercise's Reward, when a pass masters a Competency or a whole Track: a **Competency celebration**, or the **Track finale**, the biggest piece in the game, which plays instead when both are mastered at once. Each is picked from its own Pool. Mastering a Domain gets a one-line message instead.

**Launch teaser**:
A brief Scene, about 2 seconds, shown when the game starts, picked at random from the Launch teasers' Pool.

**Pool**:
A folder of Scenes outside the Story, such as the Launch teasers or the Competency celebrations, that plays one of them at random each time. Its Scenes have no Endings and no Chapter, and are reviewed like the Story's: tossed ones never play.
_Avoid_: playlist, set
