"""Preflight a llama.cpp chat request against a per-run token budget."""
import json
import urllib.request


class BudgetExhausted(Exception):
    pass


def post(url, path, payload):
    request = urllib.request.Request(url.rstrip("/") + path, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def prompt_tokens(url, messages):
    prompt = post(url, "/apply-template", {"messages": messages})["prompt"]
    return len(post(url, "/tokenize", {"content": prompt, "add_special": True,
                                       "parse_special": True})["tokens"])


def call(url, messages, seed, temperature, used, limit, model_call):
    if limit is None:
        return model_call(url, messages, seed, temperature)
    estimate = prompt_tokens(url, messages)
    # Reserve a small margin for template/backend differences.
    available = limit - used - estimate - 8
    if available < 1:
        raise BudgetExhausted("Insufficient tokens for the next chat request")
    raw, usage = model_call(url, messages, seed, temperature, max_tokens=min(1000, available))
    if not isinstance(usage.get("total_tokens"), int):
        raise ValueError("Backend did not report token usage")
    return raw, usage
