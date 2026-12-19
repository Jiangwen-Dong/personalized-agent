"""Tool discovery is separate from authorization. All messages stay in process."""

import json

from personal_agent.tools import Toolbox, schema


def rpc(box, request):
    """Small JSON-RPC exercise using MCP tool method names, without a transport."""
    result = {"jsonrpc": "2.0", "id": request["id"]}
    if request["method"] == "tools/list":
        tools = []
        for name in box.allowed():
            fn = schema(name)["function"]
            tools.append({"name": name, "description": fn["description"], "inputSchema": fn["parameters"]})
        result["result"] = {"tools": tools}
    elif request["method"] == "tools/call":
        params = request["params"]
        obs = box.dispatch(params["name"], params["arguments"])
        result["result"] = {"content": [{"type": "text", "text": json.dumps(obs)}],
                            "isError": obs["status"] in ("denied", "invalid_arguments")}
    else:
        result["error"] = {"code": -32601, "message": "Unknown method"}
    return result


def retry(read, attempts=2):
    for attempt in range(attempts):
        try:
            return read()
        except TimeoutError:
            if attempt + 1 == attempts:
                raise
    raise ValueError("No attempts.")


def experiment():
    box = Toolbox({"notes": [], "memory": False, "plan": None})
    advertised = rpc(box, {"id": 1, "method": "tools/list"})["result"]["tools"]
    trace = []
    for n, (name, arguments) in enumerate([
        ("search", {"query": "secret"}), ("calculate", {"expression": 7}),
        ("calculate", {"expression": "7 * 6"}), ("save", {"approved": True}),
    ], 2):
        request = {"id": n, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
        reply = rpc(box, request)
        value = json.loads(reply["result"]["content"][0]["text"])
        trace.append((reply["id"], name, value["status"]))
    attempts = []

    def read():
        attempts.append("read")
        if len(attempts) == 1:
            raise TimeoutError()
        return "confirmed"

    def effects(reuse):
        store = {}
        for attempt in range(2):
            key = "create-task" if reuse else str(attempt)
            store.setdefault(key, "Prepare notes")
            if attempt == 0:
                continue  # The first commit succeeded but its acknowledgment was lost.
            return len(store)

    status = retry(read)
    return {"advertised": [t["name"] for t in advertised], "calls": trace,
            "read": status, "read_attempts": len(attempts),
            "write_effects": {"new_id": effects(False), "stable_id": effects(True)}}


def check(data):
    if "search" in data["advertised"] or [r[2] for r in data["calls"]] != [
            "denied", "invalid_arguments", "ok", "denied"]:
        raise AssertionError("A tool description never grants access.")
    if data["read_attempts"] != 2 or data["write_effects"] != {"new_id": 2, "stable_id": 1}:
        raise AssertionError("A retried write needs a stable key.")
