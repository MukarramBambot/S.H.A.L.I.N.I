"""Tool registry — the menu of real actions the model can choose from.

Each tool is a plain Python function wrapped with @tool(...), which records:
  - the name the model calls,
  - a description (the model reads this to decide *when* to use it),
  - a JSON-schema of the arguments,
  - execution policy (unreviewed mutations are isolated by default).

The agent loop reads schemas() to tell the model what's on the menu, and uses
dispatch() to actually run whatever the model picked.
"""

_TOOLS = {}


def tool(name, description, parameters=None, confirm=False, *, execution="isolated"):
    """New mutations stay isolated until a reviewed scoped adapter exists.

    Registration is trusted Python code, not model-controlled policy or a sandbox.
    """
    if execution not in ("read_only", "strict_write", "isolated"):
        raise ValueError("Unknown tool execution policy")
    if execution == "strict_write" and name != "write_text_file":
        raise ValueError("Only the file writer supports strict authorization")
    parameters = parameters or {"type": "object", "properties": {}}

    def wrap(fn):
        if execution == "isolated":
            # Guard direct imports too, exposing no unguarded __wrapped__ callable.
            def guarded(*args, **kwargs):
                return authorization_required(name)
            guarded.__name__ = getattr(fn, "__name__", name)
            guarded.__doc__ = fn.__doc__
            fn = guarded
        _TOOLS[name] = {
            "fn": fn,
            "confirm": confirm,
            "execution": execution,
            "schema": {
                "type": "function",
                "function": {
                    "name": name,
                    "description": description,
                    "parameters": parameters,
                },
            },
        }
        return fn

    return wrap


def schemas(only=None):
    """The tool definitions to hand the model.

    Pass `only=[names]` to expose just a subset — that's how each specialist agent
    is given only the tools for its department. `only=None` returns the full menu.
    """
    if only is None:
        return [t["schema"] for t in _TOOLS.values()]
    allowed = set(only)
    return [t["schema"] for name, t in _TOOLS.items() if name in allowed]


def needs_confirm(name):
    return name in _TOOLS and _TOOLS[name]["confirm"]


def is_isolated(name):
    return name in _TOOLS and _TOOLS[name]["execution"] == "isolated"


def authorization_required(name):
    return {"status": "authorization_required", "error": "authorization_required", "tool": name}


def dispatch(name, args):
    """Legacy dispatch; filesystem mutation requires the separate strict gate.

    Other mutations remain isolated by their registered callable as well.
    """
    from brain.execution_scope import check
    check()
    # No model-supplied kwargs may inject an out-of-band context or callback.
    if name in ("write_text_file", "make_folder", "delete_file"):
        return {"status": "authorization_required", "error": "authorization_required", "tool": name}
    entry = _TOOLS.get(name)
    if entry is None:
        return f"(no such tool: {name})"
    from brain.execution_scope import current, timeout
    request = current()
    if name == 'read_text_file' and request is not None:
        # This closed adapter is disposable; mutations and stateful providers are not.
        if type(args) is not dict or set(args) != {'path'}:
            from brain.contracts import ContractError
            raise ContractError('invalid_worker_request')
        from brain.worker_supervisor import supervisor
        result = supervisor.read(args['path'], request.metadata.request_id, check,
                                 lambda: timeout(120))
    else:
        result=entry["fn"](**args)
    check()
    return result


def dispatch_strict_write(raw_arguments, context, confirm):
    """Model-facing write gate. Never calls the compatibility writer."""
    from .strict_write import execute_strict_write

    return execute_strict_write(raw_arguments, context, confirm)


def names():
    return list(_TOOLS)
