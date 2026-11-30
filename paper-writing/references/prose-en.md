# English Prose

Project or venue conventions take precedence.

## Sentences

- **Clear actors and actions.** Prefer "We estimate X from Y" over "An estimation of X was performed based on Y." Use passive voice when the actor is irrelevant, not to hide it.
- **One idea per sentence.** Split sentences longer than about 35–40 words or with more than two subordinate clauses.
- **Old before new.** Start sentences with information the reader already has; end with the new point.
- **Unpack noun chains.** "multi-sensor anomaly detection framework performance evaluation" → "how well the framework detects anomalies from multiple sensors."
- **Explicit comparisons.** Ask "higher than what?", "which difference?", "relative to which baseline?" and write the answer in.

## Statements, not defenses

Defensive phrasing, contrast rhetoric, revision traces, and meta-commentary are listed once, in `presentation.md` (Sections 1–3), with the rule for keeping contrasts that carry information. Limitations go in the discussion; necessary scope qualifiers are written positively.

## Words

- **Stock and LLM-typical wording.** Editors notice the vocabulary that rose sharply in scientific abstracts after 2023 (Kobak et al., arXiv 2406.07016). Replace it with the specific content:
  - verbs: delve, underscore, showcase, leverage, harness, foster, bolster, navigate (a problem), streamline, elucidate;
  - adjectives and adverbs: crucial, pivotal, paramount, intricate, multifaceted, meticulous, seamless(ly), comprehensive, robust (without a stated perturbation), notably, remarkably, invaluable;
  - phrases: "plays a crucial role", "it is worth noting that", "in recent years", "a growing body of", "a testament to", "in the realm of", "the landscape of", "shed light on", "pave the way";
  - structure: paragraphs opening with "Moreover," / "Furthermore," / "Additionally,"; adjective triads; a closing sentence that restates the paragraph.
- **Calibrated hedging.** Match the hedge to the evidence: "suggests" for indirect evidence, "shows" for direct tests; avoid stacking hedges ("may potentially suggest"). State a real uncertainty once, with its source and consequence, next to the claim it limits or in the limitations section; state established results without hedges.
- **Intensifiers.** Remove "very", "highly", "significantly" unless it means statistical significance.
- **Terminology.** One term per concept; define at first use; do not rotate synonyms to avoid repetition. Use the field's own words: check new or uncertain terms against standards and the target journal's papers before using them (`terminology.md`).
- **Acronyms.** Define at first use in the abstract and again in the main text; do not define acronyms used only once.

## Common issues in English written by Chinese authors

Check these in the abstract, the introduction, and the conclusion first; editors judge language quality there.

| Issue | Example | Fix |
|---|---|---|
| Missing or extra article | "Model outputs prediction."; "The models are widely used in industry." (generic) | "The model outputs a prediction."; "Models are …" |
| Countable noun in singular without determiner | "propose method" | "propose a method" |
| Tense drift | method in past tense, results in present, mixed in one paragraph | Method and general facts: present; what was done in the experiments: past; stay consistent within a paragraph |
| Noun stacks | "multi-camera indoor scene reconstruction method accuracy" | Unpack with prepositions |
| Dangling modifier | "Using the proposed loss, the accuracy is improved." | "Using the proposed loss, the model improves its accuracy." |
| "respectively" mismatch | lists of different length, or "respectively" with one item | Match the two lists item by item |
| Chinglish stock phrases | "With the development of …", "In recent years, … has attracted more and more attention", "so as to", "what's more", "and so on", "etc." in formal claims, "make … become …" | State the specific fact; "to"; drop "and so on" |
| Missing subject | "To guarantee safety, need to stop." | Name the actor |
| Overuse of "the proposed method" | every sentence | Use the method's name or "it" once defined |
| "which" vs "that" | restrictive clause with "which" | Restrictive: "that" (or no comma); non-restrictive: ", which" |
| Plural of uncountable nouns | "informations", "researches", "equipments" | "information", "studies", "equipment" |

## Punctuation

- Use em dashes sparingly; prefer commas, colons, or parentheses. Do not use dashes to insert explanations into every other sentence.
- Hyphenate compound modifiers before a noun when ambiguity would otherwise arise ("rule-based dispatch"); do not hyphenate after the noun.
- Serial comma: follow the venue style; be consistent.

## Paragraphs

- Topic sentence states the point; the rest supports, qualifies, or contrasts it.
- Transitions carry content ("Because the environment changes after every update, …"), not filler ("Furthermore, …").
- Avoid symmetric lists of three that carry little content; list only what the evidence supports.

## Related work in English

- Organize by problem or method family; end each group with how it relates to this work.
- Avoid "To the best of our knowledge, we are the first …" unless the search scope is stated; prefer stating the specific condition prior work does not cover.
