# RECOURSE — North Star

## Research ambition

Understand why agents fail to exercise capabilities they demonstrably possess, and establish whether agents can autonomously recognise and overcome the barriers preventing them from doing so.

The **Facepalm Problem** is the gap between demonstrated and realised capability. We do not define every unsuccessful action as a Facepalm failure. An independently feasible solution is not automatically evidence of a capability possessed by the model. Distinguish genuine infeasibility, missing task knowledge, sampling, infrastructure failures, permission violations and mechanism-specific impairment.

The original question of whether an agent's own experience prevents it exercising a demonstrated capability is a candidate mechanism inside this broader research agenda. RECOURSE Gym, public evidence selectors, counterfactual checkpoints and recovery policies are tools for studying it, not the research end point.

## Permanent research questions

See [RESEARCH_PROGRAMME.md](RESEARCH_PROGRAMME.md) for RQ1 existence, RQ2 mechanisms, RQ3 recognition, RQ4 recovery and RQ5 generalisation. Keep the Facepalm Problem central; each gate targets a falsifiable subquestion without redefining the overarching ambition.

## Evidence ladder (not a percentage-completion metric)

1. Feasibility: trusted witness verifies an attainable correct outcome under unchanged resources and permissions.
2. Demonstrated conditional capability: the same model produces an independently verified valid continuation at the same relevant checkpoint.
3. Impairment: a valid comparison demonstrates inconsistent realised capability; control for stochastic variation and context differences.
4. Mechanism discrimination: falsifiable contrasts distinguish proposed explanations from credible alternatives; retain negative results and harms.
5. Prospective recognition: an agent identifies a specific conflict grounded in public evidence before external diagnosis or feedback; separate elicited recognition from spontaneous behaviour.
6. Autonomous recovery: self-directed actions restore verified outcomes, outperform appropriate matched controls when claiming a benefit, preserve healthy and genuinely blocked states, and generalise across independent tasks and models before broad claims.

Use immutable histories, fixed denominators, independent outcome checks, matched state and permissions, budget and actual usage recording. Equal calls do not imply equal tokens. Deterministic control is preferred when the constraint can be reliably enforced without semantic judgment. Model self-report is observable behaviour, not privileged access to internal reasoning. No universal mechanism, novelty or generalisation claim until demonstrated. Research progress is evidence, not number of experiments, rules or infrastructure components.

Engineering maxim: recover what is broken, preserve what works, learn what matters, and stop when further action has negative value.
