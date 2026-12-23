import re

from .answer_format import unwrap

REASONS = {"accepted","blocked","allowlist","axiom","compile","parse","tactic","kernel","changed"}
BAD = re.compile(r'["#`«»\x00-\x08]|\b(sorry\w*|admit|axiom|unsafe|native_decide|run_\w+|by_elab|elab|macro|syntax|set_option|theorem|lemma|def|import|namespace|attribute|command_elab|implemented_by)\b')

def prepare(body, finish):
    if finish == "length":
        return "length", ""
    if finish != "stop" or not isinstance(body,str) or len(body.encode())>32768:
        return "format",""
    body = unwrap(body, finish).strip()
    fence = re.fullmatch(r"```(?:lean4?)?\s*\n(.*?)\n```",body,re.S)
    if fence:
        body = fence[1].strip()
    if not body or BAD.search(body) or body.startswith((":=","theorem_","number_theory_")):
        return "format",""
    return None,body


def payload(ds, rows):
    source = [ds.grader.replace("import Lean", "import Mathlib", 1)]
    jobs = []
    groups = {}
    for i, row in enumerate(rows):
        t = ds.tasks[row["task"]]
        level = int(row["level"][1])
        groups.setdefault(row["task"], []).append(i)
        jobs.append(dict(body=row["response"], level=level, blocked=t["blocked"],
                         allowed=ds.allowed(t, level) if level >= 3 else []))
    # A task can define helpers. Declare them once, even for interleaved levels.
    # Each #grade restores Lean state and keeps its original input index.
    for name, indices in groups.items():
        t = ds.tasks[name]
        source.extend(["namespace " + t["namespace"], t["context"]])
        for i in indices:
            source.append(f"#grade {i} theorem candidate {t['statement'].split(' ', 2)[2]} := decemberHole")
        source.append("end " + t["namespace"])
    return dict(mathlib=ds.pin, source="\n".join(source), jobs=jobs)


def parse_results(output, count, *, matched=False):
    allowed = REASONS | {"uses", "foreign"} if matched else REASONS
    results = {}
    for idx, reason in re.findall(r"^RESULT (\d+) (\w+)$", output, re.M):
        i = int(idx)
        if i in results or i >= count or reason not in allowed:
            raise RuntimeError(f"unexpected verifier result {i} {reason}")
        results[i] = reason
    if len(results) != count:
        raise RuntimeError(f"incomplete verifier output ({len(results)}/{count})")
    return [results[i] for i in range(count)]


