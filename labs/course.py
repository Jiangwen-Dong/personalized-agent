"""Small, explicit course index. Model dependencies are imported only on demand."""

from dataclasses import dataclass
from importlib import import_module
import json
from pathlib import Path
import runpy
import shutil


@dataclass(frozen=True)
class Lesson:
    topic: str
    title: str
    question: str
    choices: tuple
    correct: int
    explanation: str
    torch: bool = False


LESSONS = (
    Lesson("meeting", "Evaluate a meeting brief",
           "A complete schedule has no feasible slot. What should a solver return?",
           ("An empty interval", "None", "A shorter slot"), 2,
           "An explicit absence keeps infeasibility distinct from a zero-minute task."),
    Lesson("loop", "One decision, one observation",
           "A proposed call is denied. What does it consume?",
           ("One attempt", "A calendar read", "Nothing"), 1,
           "A separate attempt budget stops loops even when a tool never executes."),
    Lesson("sampling", "Sampling, reflection and verification",
           "Independent draws succeed 60% of the time. What is the probability at least one of five works?",
           ("60%", "92.22%", "98.976%"), 3,
           "All five fail with probability 0.4 to the fifth power. A selector still needs to find a success."),
    Lesson("authority", "Typed tools, timeouts and safe retries",
           "A write times out after commit. What can prevent a duplicate?",
           ("A new request ID", "Reusing the original operation key", "Increasing temperature"), 2,
           "A durable operation key lets the receiver recognize a retry across connections."),
    Lesson("memory", "Memory, permissions and corrections",
           "Which data path can leak a corrected deadline despite a fresh database lookup?",
           ("Old conversation context", "A new integer revision", "The clock"), 1,
           "A previous assistant reply can reintroduce a superseded fact."),
    Lesson("retrieval", "Retrieval, context budgets and citations",
           "The right note is in the prompt but the answer uses a number from another split. What failed?",
           ("Source eligibility", "Indexing", "Claim grounding"), 3,
           "Retrieval found the document. The reported value still needs support from the right row."),
    Lesson("planning", "Planning, execution and replanning",
           "A required table is missing. Which step is still valid?",
           ("Compare both scores", "Summarize the available evidence", "Invent the second table"), 2,
           "A dependency graph identifies safe partial work when a prerequisite fails."),
    Lesson("policy", "When to ask, retrieve or answer",
           "Which unit should be resampled when several prompts belong to the same project?",
           ("Whole projects", "Individual tokens", "Successful prompts"), 1,
           "Resampling projects preserves dependence within a project and the paired comparison."),
    Lesson("feedback", "Personalization and unreliable judges",
           "Eight of ten rated turns were useful. Fifty turns ran. What share was rated?",
           ("80%", "16%", "20%"), 3,
           "Rating coverage is 10/50. The usefulness of the other 40 turns is unknown."),
    Lesson("tokens", "Tokenization, bigrams and loss",
           "What happens to next-token loss when target probability halves?",
           ("It doubles", "It increases by log(2)", "It stays the same"), 2,
           "Subtracting the two negative log probabilities leaves log(2) nats."),
    Lesson("decoder", "Build and train a causal decoder",
           "Change the final input token. Which logits may change with a causal mask in evaluation mode?",
           ("Only the final position", "Every position", "Only the first position"), 1,
           "Earlier queries cannot attend to later keys.", True),
    Lesson("inference", "Cache, decoding and latency",
           "Which quantity grows linearly with cached sequence length in a full KV cache?",
           ("Parameter count", "Vocabulary size", "Cached bytes"), 3,
           "Each cached position adds a key and a value per layer and KV head.", True),
    Lesson("adaptation", "Supervised learning with LoRA",
           "What changes in a low-rank adapter update?",
           ("All base weights", "Two small factor matrices", "The target labels"), 2,
           "A frozen base receives an additive low-rank update. The loss still comes from supervised labels.", True),
    Lesson("preferences", "Preferences, rewards and policy updates",
           "All sampled actions get identical rewards. What survives group mean subtraction?",
           ("Zero relative signal", "A positive signal for all", "Only the first action"), 1,
           "Every reward equals the group mean. Guard the normalization against zero variance.", True),
    Lesson("architecture", "Positions, expert routing and data scaling",
           "If all tokens choose one expert, what is most directly harmed?",
           ("Vocabulary size", "Causality", "Load balance"), 3,
           "Sparse computation is efficient only when the workload fits the available capacity.", True),
    Lesson("training", "Training systems and memory accounting",
           "Two equal microbatches use mean losses. How should their gradients be combined?",
           ("Sum unscaled", "Average", "Keep the largest"), 2,
           "Each microbatch mean needs weight one half for the same full-batch objective.", True),
    Lesson("serving", "Serving, batching and speculative decoding",
           "When is a cached prefix safe to reuse here?",
           ("Same context and authorization scope", "Same first word", "Same model alone"), 1,
           "Scope, model, revision and exact token prefix are part of the cache identity.", True),
    Lesson("teams", "Parallel tools and agent collaboration",
           "Two workers agree using one shared erroneous table. How many independent sources are there?",
           ("Two", "One", "Three"), 2,
           "Count distinct evidence and its provenance separately from worker count."),
    Lesson("vision", "Read a table from pixels",
           "An extracted value is correct but the unit is wrong. What should a claim-level grader do?",
           ("Accept the digits", "Ignore the unit", "Fail the claim"), 3,
           "Value, units, row, page and source are part of the same evidence contract."),
    Lesson("deployment", "Deployment, cancellation and recovery",
           "After an interrupted turn, what should a fresh process observe?",
           ("A committed pair or no change", "A partial plan", "A duplicated turn"), 1,
           "An answer and staged state belong in the same transaction."),
    Lesson("capstone", "Ship a reproducible agent report",
           "What should happen after tuning on a failing evaluation prompt?",
           ("Count it as fresh", "Keep it for regression and reserve new cases", "Delete it"), 2,
           "Tuning changes the role of a case. Keep the original result and freeze another set."),
)


def baseline(index):
    if index == 1:
        from labs.lab1.checks import check_slots
        from personal_agent.tools import earliest_slot
        passed, detail = check_slots(earliest_slot)
        if not passed:
            raise AssertionError(detail)
        return {"reference": detail}
    from labs.lab2.loop import run
    from labs.lab2.models import CASES, replay
    stops = {case: run(replay(case), request, allowed_day=day).stop for case, (request, day) in CASES.items()}
    if stops["loop"] != "budget" or stops["repair"] != "answer":
        raise AssertionError("Check termination.")
    return stops


def module_name(index):
    return f"labs.lessons.l{index:02d}_{LESSONS[index - 1].topic}"


def practice_path(index):
    return Path("local") / "labs" / (module_name(index).split(".")[-1] + ".py")


def copy_reference(index):
    source = Path(__file__).parent / "lessons" / practice_path(index).name
    path = practice_path(index)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with source.open("rb") as original, path.open("xb") as dest:
            shutil.copyfileobj(original, dest)
        return f"Created {path}"
    except FileExistsError:
        return f"Kept existing {path}"


def execute(index, work=False):
    if index <= 2:
        return baseline(index)
    module = import_module(module_name(index))
    experiment = runpy.run_path(str(practice_path(index)))["experiment"] if work else module.experiment
    data = experiment()
    module.check(data)
    json.dumps(data, allow_nan=False)
    return data
