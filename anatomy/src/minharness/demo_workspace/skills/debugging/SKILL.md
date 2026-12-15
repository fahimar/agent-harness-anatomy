---
name: debugging
description: Steps for fixing a failing test by changing the code, not the test.
---
1. Read the failing test and the code it calls. A subagent can survey tests for you.
2. Fix the code. Handle every edge case the docstring promises.
3. Run `python -m pytest -q` and read the output before you say you're done.
4. Save what a future session should know with `memory_save`.
