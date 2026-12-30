---
name: extend-simulation
description: Add a simulated load that shows a new feature or reproduces a fault, so it is regression tested from then on.
---

# Extend the simulation

Follow `docs/runbooks/extend-simulation.md`. In addition:

1. One load, one lesson. Write the story so that someone who has never seen the framework understands it.
2. Work out `expect:` on paper from the rows before you run anything. Show the working in the pull request.
3. Run the regression test once without `--accept`, and explain every difference before you accept it.
4. To reproduce a fault, first see the new load fail without the fix, then pass with it.
