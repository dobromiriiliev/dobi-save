"""Learn a display convention at setup. Only fixed examples enter Ollama."""

import json

from . import local

# No interpolated paths, prompts or shell output. These spellings must agree
# with the final emitters in display.js and hook.py. Zero means legacy format.
READ = ("[tuh:read {n}]\n[tuh:dict {d}] ", "[read{n} dict{d}] ", "[read {n} dict {d}] ")
BACK = ("[tuh:same as {n} results back, part {d} lines {a}-{b}]",
        "[tuh:back{n} part{d} L{a}-{b}]", "[tuh:{n} back, part {d}, lines {a}-{b}]")
PLAIN = ("[tuh:read {n}]", "[read{n}]", "[read {n}]")


def example(style):
    head = READ[style].format(n=81, d=3)
    plain = PLAIN[style].format(n=124)
    back = BACK[style].format(n=5, d=2, a=202, b=234)
    return (f"Listing A\n{plain}\nprocess ready\n"
            f"Listing B\n{head}&A=queue/|\n&B=stage/|\n&C=retry/|\n&A&Bjob\n"
            f"Listing C\n{back}\n")


def measure(port, tag, style):
    # Check extraction as well as cost. Never copy generated prose or use
    # model-generated code. The same question and JSON schema apply to all.
    fields = ("a_read_id", "b_read_id", "dictionary_size", "results_back", "part", "first_line", "last_line")
    expected = dict(zip(fields, (124, 81, 3, 5, 2, 202, 234)))
    schema = {"type": "object", "properties": {k: {"type": "integer"} for k in fields},
              "required": list(fields), "additionalProperties": False}
    question = ("Extract a_read_id from listing A. Extract b_read_id and dictionary_size from B. "
                "From the reference in C get results_back, part, first_line and last_line. "
                "Return only JSON.\n")
    return _trial(port, tag, question + example(style), schema, expected)


def _trial(port, tag, prompt, schema, expected):
    response = local.request(port, "generate", {
        "model": tag, "prompt": prompt, "format": schema,
        "stream": False, "think": False, "keep_alive": "2m",
        "options": {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 100},
    }, timeout=45)
    cost = response.get("prompt_eval_count")
    if (response.get("done") is not True or type(cost) is not int or not 32 < cost <= 4096
            or response.get("done_reason") == "length"
            or not isinstance(response.get("response"), str)):
        raise ValueError("incomplete sample")
    def unique(items):
        if len(dict(items)) != len(items):
            raise ValueError("duplicate field in calibration")
        return dict(items)

    result = json.loads(response["response"], object_pairs_hook=unique)
    correct = result == expected and all(type(v) is int for v in result.values())
    return cost, correct


def reuse_trial(port, tag, style):
    """Compare two fixed presentations of the same repeated lookup."""
    # The second read repeats the first twelve rows before a changed value.
    # Both encodings must preserve the row the question asks about.
    names = ("first_line", "last_line", "width", "start_port", "final_port")
    expected = dict(zip(names, (301, 312, 6, 4713, 8294)))
    schema = {"type": "object", "properties": {k: {"type": "integer"} for k in names},
              "required": list(names), "additionalProperties": False}
    intro = ("A listing header gives the first and last line numbers and field width (w). "
             "[r17:1-12] repeats rows 1 through 12 of read 17. "
             "Extract first_line, last_line and width from listing A. "
             "From read 18 extract the start_port and final_port. Return only JSON.\n")
    rows = "".join(f"worker {i} ready for scheduling\n" for i in range(1, 13))
    shared = "start_port = 4713\n" + "".join(f"queue {i} checked\n" for i in range(1, 12))
    def sample(header, repeat):
        text = (intro + "Listing A\n" + header + "\n" + rows + PLAIN[style].format(n=17)
                + "\n" + shared + "final_port = 6201\n" + PLAIN[style].format(n=18)
                + "\n" + repeat + "final_port = 8294\n")
        return _trial(port, tag, text, schema, expected)
    full = sample("[tuh:lines 301-312 width 6 tab]", shared)
    compact = sample("[tuh:L301-312 w6 tab]", "[r17:1-12]\n")
    print("Ollama repeated lookup calibration", tag, full, compact)
    return full[1] and compact[1] and compact[0] + 4 <= full[0]


def train(binary, model):
    """Return only a validated enum. Keep ordinary lookup usable on failure."""
    try:
        with local.server(11434, True, binary=binary) as port:
            tag, _, _ = local.local_info(port, model)
            scores = [measure(port, tag, i) for i in range(len(READ))]
            print("Ollama display calibration", tag, scores)
            candidates = [(cost, i) for i, (cost, valid) in enumerate(scores)
                          if valid and i and cost + 4 <= scores[0][0]]
            style = min(candidates, default=(0, 0))[1]
            if style:
                try:
                    if reuse_trial(port, tag, style):
                        return style + 10
                except (ValueError, OSError, TypeError, RecursionError):
                    print("Repeated lookup calibration unavailable. Keeping exact displays.")
            return style
    except (ValueError, OSError, TypeError, RecursionError):
        print("Calibration unavailable. Keeping standard output labels.")
        return 0
