"""Independent tests for the learner's scheduling function."""

from random import Random


EXAMPLES = (
    # work, busy, duration, deadline, expected
    ((540, 720), [(570, 600), (645, 660)], 45, 660, (600, 645)),
    ((540, 720), [(570, 600), (645, 660)], 45, 630, None),
    ((540, 720), [(590, 600), (555, 595)], 45, 660, (600, 645)),
    ((540, 720), [], 45, 585, (540, 585)),
    ((540, 720), [(510, 730)], 45, 720, None),
    ((540, 720), [(570, 580), (540, 620)], 45, 755, (620, 665)),
    ((540, 720), [(540, 690)], 45, 755, None),
    ((540, 720), [(480, 540), (585, 615)], 45, 660, (540, 585)),
    ((540, 720), [], 5, 535, None),
)


def generated_cases():
    """Use a minute-by-minute calendar as an oracle for small schedules."""
    rng = Random(42)
    for _ in range(100):
        work = tuple(sorted(rng.sample(range(10, 81), 2)))
        busy = [tuple(sorted(rng.sample(range(90), 2))) for _ in range(rng.randrange(6))]
        minutes, deadline = rng.randint(1, 18), rng.randint(5, 90)
        free = set(range(work[0], min(work[1], deadline)))
        for start, end in busy:
            free.difference_update(range(start, end))
        expected = next(
            ((t, t + minutes) for t in sorted(free) if free.issuperset(range(t, t + minutes))),
            None,
        )
        yield work, busy, minutes, deadline, expected


def check_slots(solver):
    cases = [*EXAMPLES, *generated_cases()]
    for index, (work, original, minutes, deadline, expected) in enumerate(cases, 1):
        busy = original.copy()
        try:
            actual = solver(work, busy, minutes, deadline)
        except NotImplementedError:
            return False, "Your turn. Implement earliest_slot in labs/lab1/solution.py, then rerun check."
        if busy != original or actual != expected:
            problem = "The function changed busy." if busy != original else f"Expected {expected}, got {actual}."
            return False, f"Case {index} failed. earliest_slot({work}, {original}, {minutes}, {deadline})\n{problem}"
    return True, f"Passed {len(cases)} schedules. Explain one invariant your algorithm maintains."
