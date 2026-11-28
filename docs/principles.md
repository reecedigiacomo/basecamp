# Principles from [All Code Is Slop (Except Mine)](https://www.youtube.com/watch?v=O_zcc6Xl12g) by Lauren Tan

- **P1.** Code is memory: each copy of something, good or bad, makes the next copy more likely.
- **P2.** Build towards high trust.
- **P3.** Nuance, and anything that requires nuance, tends to lead to slop.
- **P4.** A deterministic check that categorically eliminates the problem, instead of correcting agents.
- **P5.** Verification is the most important step.
- **P6.** Don't overrotate a small thing into a hard rule. Agents do this all the time, with comments and in general.

Why lint rules beat comments: they have clear error messages, and they fix the root cause instead of patching or hopping around it. Comments go stale easily, and they're where agents escape doing the right thing and justify doing the wrong thing. From the video's Dune framework (an app framework, strict import bans, no comments in code): with no comments, agents stop writing unsolicited markdown, since it's mostly justification for not doing the right thing.
