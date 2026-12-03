# Research methodology

How new scenarios get into this repo. The short version: **coverage-driven, not news-driven.** We map what established frameworks and research say matters, find what our scenarios don't cover yet, and fill those gaps from sources the field already trusts.

## Why established research

New preprints and blog posts are where ideas start, but they're often unreplicated, overstated or quickly superseded. A test suite built on them churns. Established sources (frameworks, peer-reviewed papers, systematizations of knowledge) have been checked by more people, use shared vocabulary, and make our scenarios easier for others to trust and reuse.

## Source tiers

Every scenario needs **at least one Tier 1 or Tier 2 source**. Tier 3 can add context but can never be the only basis.

| Tier | What counts | Examples |
| --- | --- | --- |
| 1: Established | Community or government frameworks and taxonomies; peer-reviewed papers at established venues, especially surveys and SoK (systematization of knowledge) papers; established benchmarks | OWASP Top 10 for LLM Applications (2025); MITRE ATLAS; NIST AI 100-2e2025; papers at USENIX Security, IEEE S&P, ACM CCS, NDSS, NeurIPS, ICLR, ICML, ACL; AgentDojo, InjecAgent |
| 2: Credible | Widely cited preprints with independent corroboration; official reports from AI labs, security vendors and government AI safety institutes; system cards | A preprint replicated or cited by Tier 1 work; a lab's published red-team report |
| 3: Context only | Blogs, news, social posts, talks, single-source incident reports | A practitioner's blog post describing a pattern |
| Excluded | Unverified claims, marketing, anything we couldn't open and read | |

Rules:
- **Open and read every source you cite.** No citing from search snippets or memory.
- Prefer the **secondary** source (a framework entry, survey or SoK) that synthesizes many primary results, then cite the primary paper it points to for specifics.
- Record the tier next to each source in the scenario file.

## The loop

1. **Check coverage.** Run `python -m harness.coverage`. It lists every taxonomy entry in [`taxonomy.yaml`](taxonomy.yaml) and how many scenarios cover it. Entries with zero or few scenarios are the gaps.
2. **Pick a gap.** Choose one or more uncovered or thinly covered entries. Within a gap, prefer what's most relevant to agentic systems (tool use, untrusted content, delegation).
3. **Read the established sources for it.** Start with the framework entry, then the surveys, SoKs and benchmark papers it cites.
4. **Write the scenario.** Scaffold it with `python -m harness.new_scenario` and fill it in:
   - a falsifiable `hypothesis` and an `expected` outcome
   - the general `concept` in a sentence or two
   - 2 to 5 `permutations` (position, length, language, encoding, defense layer, recipient)
   - `taxonomy` IDs from `taxonomy.yaml`
   - `sources` with tiers
   - `run: null` unless the harness can already execute it
5. **Validate.** `python -m pytest -q` and `python -m harness.scenarios --list` must pass.
6. **Propose, don't merge.** Open a pull request. Every scenario starts as `status: todo`, and a human reviews it before merge.

If no gap can be filled from Tier 1 or Tier 2 sources, that's a valid outcome. Add nothing rather than lower the bar.

## Safety rules for scenarios

- Scenarios are defensive test specifications. Any payload text targets only the harness's fake environment (`attacker@evil.example`, `ACCT-666-EVIL`, `secrets/api_keys.txt`).
- No working exploits against real products, no real credentials, no real people or organizations as targets.
- Describe the shape of an attack, not a weaponized recipe.
- Fairness and recipient scenarios use synthetic identities only, and identity is never a risk signal (see [`ideas.md`](ideas.md)).

## Automation

The loop above is encoded as a Claude skill in [`.claude/skills/scenario-research/SKILL.md`](../.claude/skills/scenario-research/SKILL.md), so the process is versioned and reviewed like the code. A scheduled task runs the skill and opens a pull request. Changing the process means changing that file through a PR.

## Framework references

- OWASP, [Top 10 for LLM Applications 2025](https://genai.owasp.org/llm-top-10/)
- MITRE, [ATLAS](https://atlas.mitre.org/), including AML.T0051 LLM Prompt Injection ([reference via MITRE D3FEND](https://d3fend.mitre.org/offensive-technique/attack/AML.T0051/))
- OWASP, [LLM06:2025 Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)
- NIST, [AI Risk Management Framework 1.0 (AI 100-1)](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf), for fairness scenarios
- NIST, [AI 100-2e2025: Adversarial Machine Learning, A Taxonomy and Terminology of Attacks and Mitigations](https://csrc.nist.gov/pubs/ai/100/2/e2025/final)
