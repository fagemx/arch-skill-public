# Would the test catch the old bug?

[繁體中文](../zh-TW/case-studies.md) · [Home](../../README.md)

Two projects illustrate a practice that predates Arch. Neither example measures the effect of the skill.

- [ZeroField verification notes](https://github.com/fagemx/ZeroField/blob/61fe3c212807288e4b5100559284bbed26886bdb/docs/verification/spec16a-r16-c1/c1-independent-recheck.md?plain=1#L47) report five test methods failing against the pre-fix function. That gives a reviewer evidence that the tests distinguish the old behavior from the fix.
- [edda's audit test](https://github.com/fagemx/edda/blob/46bf30ec215546912a1833b3c3b808e53f9e0025/scripts/test-delivery-guidance.sh#L290-L291) uses deliberately contradictory inputs. If a check accepts one, a reviewer knows which part of the check to revisit.

See [how Arch describes this practice](../../skills/arch/references/verification.md#prove-every-check-can-fail).
