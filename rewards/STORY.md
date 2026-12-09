# The Story

The Rewards tell one Story, a Chapter at a time. The learner's nth first-time
completion of any Exercise plays Chapter n (see `GLOSSARY.md`: Story,
Chapter, Cast). Each Chapter is a Scene with three Endings: the Big success
(Mastered, no hints: things go gloriously right), the Moderate success (one or
two hints: it works, but only just) and the Poor outcome (three or four hints,
up to the Full answer: a small, comic mishap). Each line below gives the best
Ending, the Big success, then the worst, the Poor outcome; the Moderate
success falls clearly in between. The Big success runs 1 to 2 seconds longer
than the other Endings, with an extra beat (see `rewards/README.md`).

Scene files are named after their Chapter: `rewards/001_wizard_spell.yaml`,
`rewards/002_...`. Everything follows the copyright rule in
`rewards/README.md`: evoke the genres, never copy them. No names from any
franchise, no recognisable designs, no quotes.

## Two worlds, rarely crossed

Each Chapter takes place in **one** world: the quest world (fantasy) or the
starship world (sci-fi). At most a tenth of the Chapters are crossovers
(five of 57), and every crossover is an **accident**: the Glitch crashes, the
Portal flickers open for a moment, and someone tumbles into the wrong world,
bewildered. Nobody crosses on purpose, and the worlds never team up.

- **The quest world** is good against bad. The Wizard, the Halfling and the
  Knight are the heroes; the Orcs and the Skeletons are the villains; the
  Dragons are a chaotic wildcard who get along with nobody.
- **The starship world** is mostly the bridge crew with each other, and their
  encounters with aliens, friendly (Fuzz, Goo), rival (the Blade Warrior) or
  hostile (the Raiders).

## Cast

**Quest world: heroes**
- **The Wizard:** blue robe, pointy hat with a gold star, white beard, wooden staff. Earnest, a little absent-minded.
- **The Halfling:** a small hooded adventurer with big feet and a satchel. Brave, sneaky, always hungry, and a bit cute.
- **The Knight:** in armour with a red plume, on a loyal horse who has opinions.

**Quest world: villains** (never cute; beaten comically, never cruelly)
- **The Brute:** a big, scarred orc with tusks, a spiked pauldron and a cleaver. Strong, short-tempered.
- **The Scout:** a wiry, hooded orc with a bow and a sneer. Sly, quick to laugh at others.
  The two look nothing alike (different builds, gear and skin tones), and at most two orcs are ever on screen.
- **The Skeletons:** skeleton soldiers with rusty swords, round shields and glowing red eyes. Several can appear at once. When beaten, their bones fall apart, which is undead and so never grim.

**Quest world: the wildcards**
- **The Red Dragon:** big, dark red, grumpy and greedy. Raids whoever is nearest and roasts whatever annoys it.
- **The Green Dragon:** long and serpent-like, with no legs to speak of, a frilled head and a forked tongue. Slithers, coils and strikes; steals shiny things.
  The two Dragons don't like each other either.

**Starship world**
- **The Crew:** three crew members in plain coloured shirts. The Captain wears gold (and carries a coffee mug), the Science Officer blue, and **the Red Shirt** red. The Red Shirt is unlucky, but always comes back.
- **The Starship:** small and rounded, with one glowing engine (no saucer-and-nacelles shape).
- **The Shuttle:** the Starship's little runabout, in matching hull colours, with the pilot's face in its window.
- **Bolt:** a boxy helper robot on one wheel, with a blinking antenna.
- **Pip:** a tiny green alien with two antennae tipped with yellow bulbs (first seen peeking up in Chapter 2). Cute and hungry.
- **Fuzz:** a friendly alien, a round pink-purple ball of fur with eyes on stalks. Cute; sheds when nervous.
- **Goo:** a friendly gooey alien, a wobbly green blob that leaves a trail and can stretch.
- **The Blade Warrior:** a proud alien with antennae and a crescent blade, a rival who becomes a friend.
- **The Raiders:** hostile armoured, beetle-like aliens with mandibles, and their spiky ship.

**The trouble-maker**
- **The Glitch:** a tiny static-crackling gremlin that lives in the Starship's computer. It is a Pod stuck in a crash loop, and every Scene it appears in shows that the same way:
  - **It crashes.** It freezes, goes grey, falls apart into static and vanishes, then pops back in at the same spot.
  - **It counts.** A row of tally marks over its head, its restart count, grows by one with every crash.
  - **It backs off.** Each comeback waits longer than the last: one beat, then two, then four.
  - **Root cause: it carries too much.** It grabs things (mugs, tools, snacks) until it swells and pops: it runs out of memory.
  - **The fix:** a limit. In Chapter 44 Bolt takes its extra load away before it pops (a backpack it can't overfill is the same idea); then it stays up and the tally stops growing.
  The Glitch appears only in Chapters 28, 29 and 44; the starship world's other Chapters are the crew and the aliens.
  A Glitch Scene may carry a caption such as `Restarts: 3`.

**The doorway between worlds**
- **The Portal:** a big glowing oval with a bright white-and-cyan rim around a swirling violet, magenta and cyan spiral (`rewards/cast/portal.yaml`). The Glitch's crashes tear it open for a moment at a time; it flickers, shrinks and pops shut.

## Act I — Two Worlds (Chapters 1–12)

Introductions that alternate between the quest world and the starship world.

| # | Chapter | World | Big success | Poor outcome |
|---|---|---|---|---|
| 1 | The Wizard's Spell | quest | The bolt bursts into fireworks; the Wizard hops for joy | He reads the answer from a scroll and shrugs |
| 2 | Beam Down | starship | The Crew materialise and strike a pose | Only two arrive; the Red Shirt is left on the pad, confused |
| 3 | The Halfling's Breakfast | quest | The Halfling juggles three apples and eats them all | An apple bonks it on the head |
| 4 | First Light | starship | The Starship powers up and zooms off in a streak | The engine coughs a smoke ring and the ship lurches |
| 5 | Bones Before Breakfast | quest | A Skeleton sentry marches its whole patrol, about-turns smartly and raises its sword, eyes flaring (the Moderate success: a rib pops out mid-march and it shoves it back) | It trips over its own sword and collapses into a pile of bones, the skull on top, eyes blinking |
| 6 | Hello, Fuzz | starship | Fuzz takes a run-up and bounces in a big somersault, landing with its eyes popping up proudly | A huge sneeze leaves Fuzz half-bald |
| 7 | The Orcs Arrive | quest | The Brute stomps in and cleaves a boulder in two, and the Scout's arrow thunks into a post beside it; they snarl | The Brute's cleaver sticks in the boulder; he yanks it free, flies backwards onto his rump, and the Scout sniggers |
| 8 | Goo Says Hi | starship | Goo stretches tall, slingshots itself in a big arc and lands perfectly, then waves | Goo splats flat and slowly re-forms |
| 9 | The Knight Rides | quest | The Knight gallops past, pennant waving | The horse stops dead and the Knight slides off |
| 10 | Bolt Online | starship | Bolt boots up, spins and salutes | Bolt reboots three times and blinks an error face |
| 11 | The Sleeping Dragon | quest | The Red Dragon wakes, rears up and roars a long jet of fire that torches a tree (the Moderate success: it lifts its head and snorts a short puff of flame) | It doesn't wake; it just snores smoke |
| 12 | The Blade Warrior | starship | The Warrior swings the crescent blade in an expert, flowing combo (the Moderate success: one clean swing) | The Warrior tries to swing it and drops it |

## Act II — Rivals and Raiders (Chapters 13–28)

The heroes of each world train, meet their enemies and get into scrapes. The
Glitch appears on the bridge at the end.

| # | Chapter | World | Big success | Poor outcome |
|---|---|---|---|---|
| 13 | Wizard's Apprentice | quest | The Wizard teaches the Halfling a sparkle spell, and it works | The Halfling's spell turns its hat into a frog |
| 14 | Away Team | starship | The Crew and Bolt land on a planet; Bolt drills a glowing crystal cleanly out of a rock and the Captain holds it up (the Moderate success: one plain drill, a small chip comes loose) | The crystal shatters and the Red Shirt is covered in glitter |
| 15 | Steel and Bone | quest | The Knight duels a Skeleton soldier: a flurry, a parry, then a clean strike sends its skull spinning while the body gropes for it | The Knight's sword sticks in the Skeleton's ribs, and it walks off wearing it |
| 16 | Fuzz Meets Goo | starship | They bounce together and make a fuzzy-goo friendship | Fuzz gets stuck in Goo, covered in fur blobs |
| 17 | Orc Ambush | quest | The Brute and the Scout leap out; the Knight's shield bounces the Brute into the Scout and they tumble away | The Knight hides behind his shield; the Scout's arrow pings off his helmet |
| 18 | Target Practice | starship | The Captain's ray gun pops every target drone | Every shot misses and a drone wobbles off cheekily |
| 19 | The Forge | quest | Sparks fly and a gleaming sword is raised | One feeble spark and the blade snaps in half; the tip falls away and the Knight stares, dismayed |
| 20 | Shuttle Docking | starship | The shuttle docks perfectly with blinking lights | It bumps, bounces and tries again |
| 21 | Sneaking Past the Dragon | quest | The Halfling tiptoes past the Red Dragon and grabs the treasure (the Moderate success: the Dragon wakes and looks at the Halfling, who runs off with a bag of coins) | The Dragon wakes and breathes a short burst of fire; the Halfling flees empty-handed |
| 22 | The Bridge | starship | The ship lurches and the Captain's coffee mug flies up; the Science Officer dives, catches it without a drop (the Moderate success: she catches it but a splash sloshes onto the floor) and hands it back, and the Captain raises it in thanks | The mug lands upside down on the Captain's head, coffee dripping; the Science Officer winces |
| 23 | The War Dance | quest | Two Skeletons stomp and clash their shields in perfect time before battle, eyes flaring together | One's skull rolls off mid-stomp and the other kicks it away by accident |
| 24 | The Blade Duel | starship | The Warrior and the Captain spar; the Captain's ray-sword cuts the Warrior's spear in half, the blade drops, and they bow | Both slip and land on their bottoms |
| 25 | Wizard Duel | quest | The Wizard out-sparkles a rival's spell | Both spells fizzle and the two wizards shrug |
| 26 | Goo in the Engine | starship | Goo unclogs the engine and it purrs | Goo gets sucked in and pops out as a bubble |
| 27 | Archery Contest | quest | The Halfling's arrow splits the Scout's arrow in the bullseye, and the Scout snaps his bow in a rage | The arrow lands short and the Scout sneers |
| 28 | Enter the Glitch | starship | The Glitch crackles out of a console, grabs the Captain's mug, swells and crashes (grey, static, gone; one tally mark); the Captain catches the mug as it falls and the Science Officer notes the restart on her pad | It pops back in on the Captain's head, holding the mug, two tally marks; coffee everywhere |

## Act III — The Portal (Chapters 29–44)

The Glitch keeps crashing, and each bad crash flickers the Portal open, until
Bolt finds the cause (Chapter 44). The villains of the quest world grow bolder
and the Raiders find the Starship.

| # | Chapter | World | Big success | Poor outcome |
|---|---|---|---|---|
| 29 | The Rift | crossover | The Glitch crashes hard in the engine room and the Portal flickers open; the Red Shirt, sucked towards it, grabs a rail and hauls himself back as it pops shut | The Red Shirt tumbles through into a forest, blinks at a tree, and is spat back out onto the bridge in a heap |
| 30 | Skeleton Patrol | quest | The Halfling sneaks past two Skeleton sentries, hiding behind a rock as they turn, and slips away unseen | A sentry turns; the Halfling freezes mid-tiptoe and flees, both Skeletons clattering after it |
| 31 | Fuzz in the Forest | crossover | Fuzz drops out of a flicker of the Portal beside the Halfling; the Halfling tosses it an apple and they munch side by side | The Halfling mistakes Fuzz for a hedgehog and chases it with a stick; Fuzz sheds tufts as it flees |
| 32 | The Orc Engineer | quest | The Brute builds a catapult and works its levers: release, wind back, fire; the boulder sails over and smashes the Knight's training dummy | He pulls the wrong lever; the arm whips round and flings him off screen |
| 33 | Raiders! | starship | A spiky Raider ship attacks; the Starship rolls, dodges every shot and fires back, and the Raider ship limps off smoking | A shot singes the Starship's tail, and it spins away trailing smoke |
| 34 | The Dragon's Mood | quest | The Red Dragon swoops on the orc camp and scatters the Brute and the Scout, then turns on the Knight, who raises his shield just in time | It roasts the Knight's plume to a stub and flies off laughing smoke |
| 35 | Boarding Party | starship | A Raider bursts through a hatch; the Captain ducks its swipe and the Red Shirt slams the hatch on it | The Raider chases the Red Shirt round the bridge, mandibles clacking |
| 36 | Stowaway | starship | The Red Shirt opens his lunchbox and Pip, the little green alien, pops out holding his sandwich; he offers it half, and Pip hops onto his shoulder, munching | Pip gulps the whole sandwich and burps; the Red Shirt stares into the empty box |
| 37 | The Ladder | quest | Skeletons climb a ladder up the Wizard's tower; he pushes it away with his staff and they topple in a clatter of bones | He pushes, it swings back, and a Skeleton grabs his hat |
| 38 | The Sample | starship | The Science Officer studies a dab of Goo in a jar; it oozes out, and she catches it neatly in a second jar | It escapes, climbs her arm and sits on her head |
| 39 | Knight vs Brute | quest | The Knight parries the Brute's cleaver twice, then knocks it out of his hand; the Brute runs | The Brute's swing chops the Knight's sword in half; the Knight backs away |
| 40 | Knight vs Drone | crossover | A drone falls through a flicker of the Portal; the Knight charges and his lance knocks it out of the sky | The drone dodges and the Knight charges off screen |
| 41 | First Contact | starship | A huge, gentle alien appears at the viewport; the Captain offers his mug as a gift, and it gives back a glowing gem | It sneezes, and the bridge is coated in alien goo |
| 42 | The Halfling Thief | quest | The Halfling sneaks into the orc camp and swipes the map from under the sleeping Brute's nose | The Brute wakes, and the Halfling flees with the Brute's sock instead |
| 43 | Red Shirt's Luck | starship | The Red Shirt dodges a sparking console, a falling panel and a rolling Bolt, a lucky streak | A spark, a panel, then Bolt, one after another |
| 44 | Overload | starship | The Glitch grabs a wrench, a mug and a snack and swells; Bolt plucks them away just before it pops, and it stays up | It pops with a bang, the Portal tears wide, and the tally races up |

## Act IV — Siege and Repair (Chapters 45–57)

In the quest world the villains lay siege to the keep; on the Starship the
crew meet more aliens, and the Portal is shut for good.

| # | Chapter | World | Big success | Poor outcome |
|---|---|---|---|---|
| 45 | Skeleton Overboard | crossover | A Skeleton soldier is sucked through the torn Portal onto the Starship; it floats helplessly in zero gravity and Bolt herds it back through | Its bones drift apart around the bridge, and Bolt gathers them up one by one |
| 46 | The Green Dragon | quest | The Green Dragon slithers up and snatches the Knight's shiny shield; a tug of war, and the Knight yanks it back and the Dragon slithers off sulking | The Dragon slithers off with the shield, the Knight chasing after it |
| 47 | The Space Squid | starship | A huge friendly space squid wraps its tentacles round the Starship; the ship barrel-rolls free, and the squid waves it off with a tentacle | The squid gives the ship a big hug and lets go; it wobbles away bent and dizzy |
| 48 | The Wizard's Ward | quest | The Wizard raises a glowing wall; a Skeleton charge bounces off it, bones flying | The wall flickers and a single Skeleton strolls through and bonks him |
| 49 | Shields Up | starship | The Raiders return; Goo stretches across a hull breach like a shield and blocks every shot, then pops back into shape | Goo wobbles, shots fly through, and the Red Shirt is left smoking |
| 50 | The Knight's Leap | quest | The Knight and his horse leap a wall of fire, land, and charge straight through the Skeletons beyond | The horse refuses; the Knight sails over alone and lands in a heap |
| 51 | Lost in Translation | starship | Fuzz squeaks at the Captain; Bolt's screen shows the meaning (a picture of a snack), the Captain hands Fuzz a snack and Fuzz bounces happily | Bolt's screen shows the wrong picture (a mug); the Captain hands Fuzz hot coffee and its fur stands on end |
| 52 | Siege of the Keep | quest | The Brute and the Skeletons storm the keep; the Knight, the Wizard and the Halfling hold the gate and drive them back | The gate gives way and the heroes retreat up the tower |
| 53 | The Dragon Turns the Tide | quest | The Red Dragon swoops over the siege and torches the Brute's battering ram to ash; the Brute flees with his rump smoking | The Dragon sneezes a puff of smoke instead of fire; the Brute shrugs and keeps ramming |
| 54 | The Blade Warrior Returns | starship | The Blade Warrior beams aboard mid-Raider attack and slices the boarders' guns in half; the Captain salutes her | She beams aboard facing the wrong way and the Raiders tie her up |
| 55 | Alien Chess | starship | The Captain and the Blade Warrior play chess on a big board; the Captain's last move topples her king, and she bows | She sweeps the Captain's pieces off the board in one move, and he slumps |
| 56 | Closing the Portal | crossover | The Wizard and the Captain, each on their own side, push the Portal shut together; it shrinks to a dot, and they wave goodbye through the last gap | It closes on the Red Shirt's shirt tail; he tugs it free and falls backwards |
| 57 | A New Galaxy | starship | The Starship powers up and jumps through a tunnel of streaking stars, arrives before a bright new spiral galaxy, and does a victory loop | The engine coughs; the ship lurches a short hop, puffs smoke, and the galaxy stays a speck in the distance |
