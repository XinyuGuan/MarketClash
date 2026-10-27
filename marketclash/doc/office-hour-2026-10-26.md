# Office Hour Notes · 2026-10-26

Summary of a short office-hour conversation with John Yang (course TA, author of CodeClash and
ProgramBench) about choosing a course project. The raw transcript is not included.

## Questions raised

The goal was a course project on coding agents with the potential to grow into a longer research
project. Before the meeting, two pilot experiments had been run to get familiar with the
infrastructure of ProgramBench and CodeClash: (1) giving a coding agent the real test cases of a
ProgramBench task, to see whether it then passes all of them; and (2) in CodeClash, comparing a
player's version *n* against its own earlier versions, as a measure of whether an agent actually
improves over rounds rather than only beating its current opponent. The second experiment gave noisy
results: one player improved a lot over its first version, while another's version 10 was only
50/50 against its version 1, so winning against an opponent did not imply beating its own history.

John asked whether the interest was in building a new benchmark or in building an agent that does
well on existing ones. The answer was a new benchmark, as a way to gain new insights.

## Direction suggested

John noted that ProgramBench has been adopted more widely than CodeClash so far, probably because
people still prefer static task instances with a large verification set over relative, Elo-style
rankings. He still likes **competition as a form of verification**, and identified the main weakness
of CodeClash as **unrealistic arenas**: programming games are valid and fun to watch, but they do not
translate to real economic value.

His suggestion was to keep CodeClash's framing (coding agents write code that runs against each
other) but make the environment far more tethered to reality. As an example, he proposed a
**synthetic market**: several language models (possibly alongside other bots) write code that trades
in the market and against each other. Having models write trading code, rather than trade directly,
fits domains such as high-frequency trading, where an LLM is too slow to act live and letting a model
trade directly raises controllability issues. The CodeClash paper also mentions financial markets,
urban planning, cybersecurity and multimodal arenas as possible extensions.

## Follow-up

The plan was to research these directions and send a concrete proposal for brief feedback. John asked
for requests to go through a private Ed post that tags him (his email inbox is overloaded), ideally
as a Google Doc so he can comment directly. That proposal became
[`cs329z_proposal_v2.pdf`](cs329z_proposal_v2.pdf); his feedback is in
[`proposal-feedback.md`](proposal-feedback.md).
