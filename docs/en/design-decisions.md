# How much review does a change need?

[繁體中文](../zh-TW/design-decisions.md) · [Home](../../README.md)

A button label and a payment retry can both fit in a one-line patch. The risk is what changes for the person pressing the button. Arch starts with [triage](../../skills/arch/SKILL.md#step-0-triage-the-change) so the scope of the review can follow that risk.

For the retry example, ask who creates the request identifier. A new identifier on every server attempt makes a retry look like a new purchase. Reusing the video prompt as the identifier has the opposite problem. A customer might want two versions with the same prompt.

Ask the agent for a test that catches both mistakes. Then ask what it actually ran. A proposed test can guide a decision, but only an observed result belongs in a test report. See the [verification guide](../../skills/arch/references/verification.md).
