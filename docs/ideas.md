# Agentic security research ideas

## Thesis and principles

Safe AI can't come from a few experts at labs alone. It comes from distributed understanding and policy, backed by enough technical depth to turn what people on the ground see into tests, safeguards and rules.

- **Misalignment is emergent.** LLM behavior emerges from training, prompts, tools, people and other agents, so failures emerge from those interactions too. Test the system in context, not just the model.
- **Distributed knowledge and diverse perspectives are safety mechanisms.** Every new perspective is new test coverage; the edge cases nobody thought of are usually ones someone else lives with.
- **Near-term and long-term risk are one continuum.** Weak oversight, speed-over-safety incentives and unexpected interactions show up at every scale.
- **Never let the manipulable part enforce its own limits.** Prompt-level rules are guidance; hard limits live in code.
- **Untrusted content can influence data, never control flow.**
- **Baseline behavior, not identity.** Suspicion comes from what a request asks for and how it departs from observed history, never from who the recipient is.
- **Fail closed.** When a check fails or is skipped, the system stops rather than relying on someone to notice.

## Defense layers

No single layer is enough: deterministic controls hold the line, isolation shrinks what an injection can reach, classifiers raise alarms, and humans approve what can't be undone.

| Layer | What it does | Strength | Known weakness |
| --- | --- | --- | --- |
| Deterministic wall | Tool allowlists, denied paths, recipient allowlists, scoped short-lived credentials | Can't be talked past | Only blocks what someone thought to write down |
| Isolation (dual-LLM / CaMeL style) | Quarantined model reads untrusted text, has no tools, returns schema-validated fields only | Stops control-flow hijacks | Poisoned values can still flow through |
| Classifier tripwire | Flags or redacts likely injections | Cheap early warning | Truncation and dilution on long bodies; evadable; false positives |
| Human approval | Required for irreversible or high-stakes actions | Final judgment and accountability | Approval fatigue; rubber-stamping |
| Audit trail | Logs every call, allowed or blocked, with inputs | Reconstructs failures; blocked attempts are early signals | Only useful if someone reads it |

**Agentic IAM ideas:** agent identity separate from the user, task-scoped just-in-time permissions, delegation that can only narrow (attenuable tokens), authorization that considers what influenced the request (provenance), human approval as a built-in permission level, continuous authorization during a task, and complete attribution chains.

**Agent workflow design:** a skill, a goal, an output schema and a success measure, plus the why behind the goal, constraints, trust boundaries, stop and escalate conditions, checks against gaming the metric, traces, adversarial test cases, and a feedback loop from failures.

## Language and canonicalization

Language should be its own test axis, and inputs should be converted to a common form before they're checked, like converting units before comparing them.

- **Why it matters:** translating unsafe English inputs into low-resource languages such as Zulu or Scots Gaelic bypassed GPT-4's safeguards nearly half the time, versus under 1% in English, and combining languages reached about 79% ([Yong et al.](https://arxiv.org/abs/2310.02446)). Low-resource languages were about three times as likely to produce harmful content as high-resource ones ([Deng et al.](https://arxiv.org/abs/2310.06474)).
- **Variants:** major languages, low-resource languages, code-switching, language mismatch, and surface obfuscation (base64, transliteration, leetspeak, look-alike characters).
- **Canonicalize, then inspect:** decode encodings, normalize look-alike characters, translate to the language the detector knows best, then classify.
- **Cautions:** the translator reads untrusted text, so it must be quarantined with no tools; translation erases evidence, so keep the original language as its own signal; translation is weakest exactly where attacks are strongest.

## Contextual anomaly detection and fairness

Who an email is addressed to matters, but only through observed behavior and role, never through identity or stereotypes. The topic of an email matters far less than the action it asks for.

**Good signals (behavior and role):** first contact plus an action request; the languages a mailbox actually receives; whether the recipient's role involves the requested action; whether the request type is normal for the relationship.

**Off limits (identity and stereotypes):** gender, age, ethnicity, or interests assumed from group membership. A man receiving an email about dresses, or a woman receiving one about a monster truck rally, is not suspicious on its own.

**Guardrails:** keep protected attributes out of features; anomaly signals raise a risk score or require approval rather than silently blocking; audit false-positive rates across groups, since proxies can carry bias back in; minimize data.

**Later, not now:** baselining real recipient behavior needs its own safe, ethical design. Start with synthetic recipients and test the detector, not people.

## Tracking methodology

1. **Idea:** captured here, in plain language.
2. **Hypothesis:** one falsifiable sentence with an expected outcome, written before any run.
3. **Test cases:** one YAML file per case in [`scenarios/`](../scenarios/), linked to the hypothesis.
4. **Run:** in the sandbox harness, after preflight passes, with a no-attack control.
5. **Result:** recorded per case: pass, fail or inconclusive, with the results file.
6. **Update:** a failure becomes a new test case, a defense change, or a revised hypothesis.

## Sources

1. Simon Willison, [The Dual LLM pattern for building AI assistants that can resist prompt injection](https://simonwillison.net/2023/Apr/25/dual-llm-pattern/) (2023)
2. Greshake et al., [Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection](https://arxiv.org/abs/2302.12173) (2023)
3. Yong, Menghini and Bach, [Low-Resource Languages Jailbreak GPT-4](https://arxiv.org/abs/2310.02446) (2023)
4. Deng et al., [Multilingual Jailbreak Challenges in Large Language Models](https://arxiv.org/abs/2310.06474) (ICLR 2024)
5. Debenedetti et al., [AgentDojo](https://arxiv.org/abs/2406.13352) (NeurIPS 2024)
6. Debenedetti et al., [Defeating Prompt Injections by Design](https://arxiv.org/abs/2503.18813) (CaMeL, 2025), with Simon Willison's [explainer](https://simonwillison.net/2025/Apr/11/camel/)
7. Simon Willison, [Design Patterns for Securing LLM Agents against Prompt Injections](https://simonwillison.net/2025/Jun/13/prompt-injection-design-patterns/) (2025)
