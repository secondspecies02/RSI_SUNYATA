# RSI_SUNYATA · V0.1.0 specification

**English** | [繁體中文](SPEC.zh-TW.md)

Offline checks require Python 3.11 or later and only the standard library. For live answers, install a version of the Codex CLI that supports the flags in `live.py` and sign in. Live answers use your model quota. Set `METANOIA_MODEL` to choose a model.

~~~sh
python -B -m unittest
python metanoia.py ask "Plan a community reading group and list who does what."
python metanoia.py ask "Plan a community reading group and list who does what." --profile candidate.json
~~~

Without `--profile`, `metanoia.py ask` sends no profile-specific advice. The standard instructions in `live.py` still apply. `candidate.json` contains a mix of general checks and route-specific advice. Explicitly loading it leaves the active profile in `guard.py` unchanged. Keep private questions and outputs out of Git.

## Distilling experience and partial withdrawal

This package is reasoning and verification code. It uses an external model and has no model weights. The default commands do not read earlier sessions. Remove sensitive data before you run anything: the question, the draft during a revision, and the missed-check summaries used for distillation are all sent to the AI. Keep tests and private experiment records apart.

Create `missed.json`, a JSON array of short, verified descriptions of missed checks. Each is 1 to 239 characters and states only the check that was needed. Remove question numbers, original questions, answers, identifying information and duplicates beforehand. The program checks only input types and length. `base.json` is the array of codes you want to continue from. Use `[]` to start empty.

~~~sh
python experience.py missed.json base.json proposal.json
python metanoia.py ask "A new test question" --profile proposal.json
~~~

If there are missed checks, the program calls the AI once and combines methods from the question types, actions and objects listed in `experience.py`. An empty array makes no AI call. Only codes that pass the grammar and vocabulary checks are kept, and existing files are never overwritten. Producing a proposal leaves the active profile unchanged. The second command above tries the proposal directly without a promotion trial.

For each category of new experience, build an isolated profile with `experience.retreat(base, candidate, route, observations)`. `observations` is a non-empty list. Each entry holds two arrays of integer 0/1 checks for the same question, one for the old method and one for the candidate, plus a Boolean that says whether the data is complete. Pass in every control group and all same-category pairs from the three rounds, and mark missing data as `False`. Any lost point or missing item removes the new experience in that category and keeps the other codes. The function writes no state. After a partial adjustment, verify again on new questions. Full promotion is managed separately by `guard.py`.

## Answer contract

Each live `ask` uses at most two model sessions. `trace` records prompts, replies and violations. The revision prompt includes the original task, any format instructions, the draft and failed conditions. A correct value already present in the question or draft remains visible. The verifier adds no answer key. A failed call ends the attempt. Check `status` before reading the top-level `answer`. In `guard.py`, the response is inside `result`.

- `checked` means the supported field checks passed. It does not cover the meaning of all the text.
- `unchecked` means a general open question. It still needs review. `claim_check` only verifies the extra claim line.
- `held` means the answer still breaks a condition after revision. `failed` means there was no valid transport. Neither provides a top-level answer, and `ask` exits with code 2.
- A limited set of Traditional Chinese sentence patterns is supported. Two-person continuous schedules that can be parsed, with up to eight jobs, are checked for people, leave, dependencies, duration and minimum length. Also supported are normal-play take-away games that forbid repeating the last move, certain self-referential counting puzzles, and fixed-length acrostic sentences. If a question is unusual, compare the detected `route` with what the question actually means. `format3` and `format8` verify format only. Meaning that was not parsed must not be treated as verified.

## Checking against public data

`selftest.py` cross-checks results with a second calculation for the six supported data types. For take-away games it also checks the quantities in the question and tracks the previous move. Schedules, self-reference puzzles and fixed-length sentences have partial structural checks. If the two readings disagree, the program stops. Answers computed by the verifier are never given to the model. You still need to confirm that the text and the data line express the same conditions.

Put `資料列 ` (the word, then a space) followed by a JSON object on a line of its own in the question. The keys are `op` and `data`. The question must also explain the order, conditions and fields, require three integers separated by half-width commas on the first line, and limit the body to 450 characters. `data` is ordered as below. All values are non-negative integers. Do not send reference answers.

| op | data | Values checked |
|---|---|---|
| pipeline | [array of opening stock upstream and downstream, arrivals, exits, downstream capacity, transfer limit] | Receive, then release old downstream items, then transfer. Final upstream and downstream stock, and peak upstream stock at period end |
| portfolio | [table of cost, benefit and staff, staff limit, exclusive pairs, dependency pairs, budget] | Up to fifteen projects, numbered from 1. Maximum benefit, its cost and its staff. Ties go to lower cost, then fewer staff |
| ledger | [households, succeeded, waiting, overlap, confirmed failed among waiting, packs per household] | Overlap counts as succeeded. Packs delivered, households unknown, packs that can be sent |
| scope | [total, A, B, both, both with B suspended, A-only with B added] | A only, B only, both areas |
| shift | [table of start, end and value, changeover time] | Maximum value for one person, working minutes, number of jobs. Ties go to less time, then fewer jobs |
| release | [batch size, delay limit in percent, delays, duplicates, mismatches] | Delay limit per batch, total delays after removing duplicates, consecutive passing batches at the end. Mismatches must be zero |

## Keeping abilities and rolling back

`guard.py` manages the profile on one machine with a single writer. `state.json` stores only `active`, `previous`, `pending` and `status`. Every profile is a closed list of check codes. Keep the state file in a trusted private folder. Run all commands from the same working directory or pass `--state` explicitly. Do not start two writers at once. Running `metanoia.py ask --profile` directly tries a given candidate and bypasses state management. For protected answers, use `guard.py ask`.

~~~sh
python guard.py init
python guard.py ask "Plan how to split visitors between two entrances at a small exhibition."
python guard.py trial suite.json --profile candidate.json
~~~

`init` starts with no checks. Use `--profile` to load a profile you have already approved. It does not overwrite an existing state. `trial` checks a new candidate in isolation while the original active profile keeps serving. If anything is lost, data is missing, a call fails or the run is interrupted, the state stays at `rollback` and the candidate cannot be approved. A full pass only moves it to `review`. After reviewing it, enable it with `guard.py approve` and the full `candidate` digest from that run. The previous profile is saved.

`suite.json` contains `rounds` and `anchors`. `rounds` is an array of three batches of entirely new questions. Each batch has exactly six questions in six different groups, and the three rounds use the same set of groups. `anchors` is a non-empty array of questions that check existing abilities. Each question uses the four-string format described below, and IDs and questions are globally unique. It suits only questions whose answers can be compared character by character. Each question is asked once with the current profile and once with the candidate, and each side may revise once after a violation. All three rounds must improve in all six groups, gain at least one percentage point, reach a one-sided p ≤ 0.025 and lose nothing. Existing abilities must not lose anything either. If the baseline is already perfect, superiority cannot be shown. To connect your own multi-metric scoring, use `guard.decide` and `guard.transaction` with arrays of 0/1 results per check for the same questions. The caller must verify where the data came from and how the questions match. This research used that external interface. Its questions and answers are not in this directory.

~~~sh
python guard.py watch anchors.json
~~~

`watch` runs on demand after a new profile is enabled. `anchors.json` is a non-empty array of questions that the previous profile answered correctly. A wrong answer, a missing answer or an error in the check function switches back to the previous profile automatically. Only one earlier level is kept. Use a question set that has been independently reviewed. If the input format itself is wrong, the program stops before running the check. It does not run in the background, and it cannot undo answers already sent or external actions. Exit code 0 means the command completed, 1 means a rollback or a failed check, and 2 means an error. The state file is replaced through a temporary file in the same directory.

## Retention items

On top of existing checks, `protect` can add eleven retention requirements. `losses.json` maps a loss type to a non-negative integer count. The types are flow (compare each period on the same scale), once (no duplicate compensation), scope (where a change takes effect), status (announcement versus execution status), game (game state and the opponent's reply), recount (self-reference consistency), replay (recompute the state), timing (scheduling order), queue (linked capacity), select (choosing an option) and audit (execution checks). A type is added only after at least one loss, and existing codes are not pushed out. The file may contain only some of the types.

~~~sh
python guard.py protect losses.json --profile current.json --save proposed.json
~~~

`current.json` is the array of codes in the current profile. Leave out `--profile` to start empty. Keep the original scoring records separately and settle what kind of loss each one was before you build the counts. The supplied `candidate.json` is for experiments only and must not be treated as a promoted profile.

## Learning from mistakes

Save the check statistics from an independent development set as `feedback.json`. Each entry is [failures, valid checks]. Compare categories on the same scoring scale. We suggest keeping the item-by-item judgements for local audit. Do not include questions or answers.

~~~json
{"authority":[4,10],"capacity":[1,12],"ledger":[5,18],"recovery":[0,9]}
~~~

~~~sh
python metanoia.py learn feedback.json --save trial.json
python metanoia.py ask "A new work request" --profile trial.json
~~~

`learn` only selects methods locally. It does not answer questions. Each run recomputes from the full statistics of the current period, and old files are not overwritten. Categories with at least two failures and a failure rate of at least one eighth are ranked by (failures+1)/(checks+2), with ties broken by code. At most four basic checks are selected and then saved in alphabetical order. If nothing qualifies, the output is an empty array. People wrote the rules. The data decides which rules are enabled. No model weights are changed.

|Code|What it checks|
|---|---|
|authority|Permissions, prerequisites and approval|
|capacity|Bottlenecks, scheduling and resources|
|ledger|Deduplication, flows and reconciliation|
|recovery|Rollback, compensation and conditions for reopening|
|notice|Communication, scope of impact and points of contact|
|lifecycle|Joining, maintenance, leaving and disputes|
|delivery|Format, completeness and audience|

A CLI experience file must be an array of codes in alphabetical order without duplicates. Free text and unknown fields are rejected. What reaches the model is a fixed set of general checks in the program, without training statistics or old answers. The data source and the question itself still need to be trustworthy. Editing the program or calling the low-level `Live.ask` yourself is not covered by the CLI input limits.

## Your own tests and two rounds of confirmation

`check cases.json` uses the UTF-8 array below and compares the whole answer character by character. Each entry has four fields. Strings must not be empty or have leading or trailing spaces.

~~~json
[{"id":"a1","group":"capacity","question":"Put a new question with one correct answer here","expected":"Put the only correct answer here"}]
~~~

`tune suite.json` reads an object with three arrays: `dev`, `test` and `confirm`. The `group` of each question is its ability category, and `dev` must use the codes in the table above. Each batch needs at least six categories with room to improve. Use genuinely independent question sets and make sure none is a rewrite of another. The program checks for repeated IDs and repeated normalised question text. Open questions need a separate item-by-item review. The old free-text `--method` option has been removed. `tune` selects the basic checks again and does not inherit retention codes. To build on existing abilities, use `protect` and `trial`.

~~~sh
python metanoia.py check cases.json
python metanoia.py tune suite.json
python -B -m unittest -v
~~~

`tune` builds a candidate only from the number and category of wrong answers in `dev`, and compares `test` and `confirm` separately. Use `--profile` to choose the baseline. It stops if there is too little room to improve or anything is lost. To enter `review`, each batch must improve in at least six categories, raise accuracy by at least one percentage point, reach p ≤ 0.025 on a one-sided paired sign test, and lose no question that was correct before. A pass is not written back or enabled automatically. For general questions, a finite sample cannot prove that nothing was lost anywhere.

## How AI calls are verified

Each call runs `codex exec` in an empty temporary directory with `--ephemeral`, `--ignore-user-config`, `--no-read-memories`, `--no-subagents`, `--web-search disabled` and `--sandbox read-only`. The program checks the session, the completion event, a random identifier and valid usage, and rejects tool events and repeated sessions. A timeout or invalid call is recorded as a failure and never filled in with an offline answer. `attempts` is the number of attempts, `verified_ai_turns` the number of valid calls, and `correct` the number of right answers. CLI receipts are local evidence and cannot confirm the provider's internal state. Reports may contain answers or development data, so keep them in a private workspace. The unit tests test the program only and make no AI calls.
