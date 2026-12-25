# Default modularity guidance

* {#g-60n1xp <arch for=architect,fixer via=prompt} The objective should not be to maximize the number of independently deployable components. It should be to minimize the amount of the system that must be understood and revalidated when any individual component changes.
* {#g-80j2vt <arch for=architect,fixer via=prompt} A module should be the largest unit of functionality whose correctness can be established independently of its consumers, and the smallest unit whose further decomposition would expose internal complexity rather than conceal it.
* {#g-a0b3ny <arch for=architect,fixer via=prompt} The right size for a module is the size that minimizes the expected lifetime cost of safely changing the system in which it participates.
