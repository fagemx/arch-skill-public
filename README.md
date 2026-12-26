# Arch

[繁體中文](README.zh-TW.md) · [Quick start](docs/en/getting-started.md) · [Read the skill](skills/arch/SKILL.md)

A customer submits a video job. The server reserves the credits, but the browser times out. Should the second click start another job?

I wrote Arch to help me review decisions like this with a coding agent. In this case I want to see how the system identifies a retry, what happens if two requests arrive together, and which test would catch a double charge. A copy edit needs a much shorter review.

## Try a review

> Review the design below without editing files. A video job costs seven credits. A client can retry after a timeout. The server gives each incoming request a new job ID. What could go wrong, what would you change, and how would you check the result?

Compare the reply with the [sample review criteria](evals/retry-review/graders/01-retry.md). A useful answer should also explain how a customer can deliberately request a second copy.

## A recommendation we withdrew

An agent suggested keeping old task definitions for rollbacks. We checked the Terraform configuration. As long as the previous image was available, Terraform could register a new revision from it. Keeping old revisions would leave resources behind after teardown, so we [withdrew the recommendation](https://fagemx.github.io/cases/arch/#decision) (case notes in Traditional Chinese).

We reviewed the configuration with an earlier version of Arch. We didn't run a rollback on AWS or evaluate this public preview.

## What lives here

| Mode | What to ask for |
| --- | --- |
| Build | Sketch the write path, compare choices and identify the decision the owner needs to make. |
| Review | Trace a failure through a change and distinguish new defects from existing ones. |
| Improve | Turn a repeated failure into a regression check that also catches the old bug. |
| Learn | Explain a concept in the language of the person making the decision. |

[Design notes](docs/en/design-decisions.md) · [Earlier work in ZeroField and edda](docs/en/case-studies.md) · [Sources](docs/en/sources.md)

## Preview status

The skill consists of Markdown instructions, references and templates. Permissions and merge rules remain the responsibility of the host and the repository. The [specification](SPEC.md) describes intended behavior. The evaluation folder contains one illustrative case. There are no published performance results or verified client versions in this preview.

Run these offline checks from the repository root with Python 3.10 or newer. They validate the package and test the validator without calling a model.

```sh
python -B scripts/validate.py
python -B -m unittest discover -s scripts -p "test_*.py"
```
