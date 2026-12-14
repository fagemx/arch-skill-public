# First review

[繁體中文](../zh-TW/getting-started.md) · [Home](../../README.md)

1. Read [SKILL.md](../../skills/arch/SKILL.md) and the [review guide](../../skills/arch/references/review.md). Review instructions before granting an agent access to a project.
2. Use a disposable project with read-only permissions. For an Agent Skills client, locate its project skill directory and copy the entire `skills/arch` directory there as `arch`. If that name exists, use a different test project. Keep this repository nearby for the [source notes](sources.md) outside the skill directory.
3. Check that the client lists `arch`. If the client supports explicit skill selection, select it. Otherwise use the [example on the home page](../../README.md) as a manual review exercise.
4. Read the response. Does it distinguish a retry from a second order? Can you follow two simultaneous requests from receipt to the balance update? Ask which observations would disprove the proposed fix.

The [sample case](../../evals/README.md) contains handwritten reference answers. No additional service is required to inspect them.
