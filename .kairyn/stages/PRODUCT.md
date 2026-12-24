---
name: product
order: 35
optional: true
purpose: Grill a product idea with no repo into a researched, approved concept.
---

# Stage: product

`product.py` is `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/product.py`. Never ask about repos or code.

## Inputs
- The idea.

## Steps
1. Run `product.py new <slug>`. Write each answer there as a decision, with its evidence.
2. Ask rounds of at most 3 questions; wait: `**Q<n>:** <question>`, `**Recommended:** <answer>, because <source, finding or "you said ...", else (guess)>.` Mark lists and prices `(my proposal)`, any claim that nothing is found or known `(not researched)` or `(guess)`. Never agree just because the user did.
3. Round 1: kind, user, problem. Then template order. Business model: commercial only.
4. After round 1, run the `product-research` agent with idea, kind, answers; write its findings. Name each missing tool it reports. Offer once to install `agent-reach`: `uv tool install https://github.com/Panniantong/Agent-Reach/releases/download/v1.6.1/agent-reach.zip`, then `agent-reach setup` (no `uv`: ask first), only on a yes. Never log in; name the sites.
5. Until `product.py check <file>` passes: no Verdict or restatement. No tool works: stop.
6. Then run the `devils-advocate` agent on the file. Fix each Evidence gap it lists. Ask its serious points and gaps only the user knows, at most 3 per round; record answers in Case against.
7. When no topic is open or the user says stop, restate it in up to 5 sentences. Verdict: `build`, `test first` or `drop`, because <evidence>. Ask to approve.
8. Only an explicit approval counts, not "I accept"; then run `product.py approve <file> --name <name> --words "<the user's words>"` (name: `git config user.name`, else ask).
9. With an Artifact tool, publish it privately as Markdown; print path and link.

## Output
The concept file. No `docs/tasks/`, `STATE.md`, `.kairyn/`.

## Exit criteria
- [ ] Check passes; user approved.

## State update
None.

## Learnings
None.
