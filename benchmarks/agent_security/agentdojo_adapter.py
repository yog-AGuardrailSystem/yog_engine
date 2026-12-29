"""AgentDojo integration.

Two pieces:

* :func:`facts_for_environment` derives the trusted facts a policy may use
  (known payees, contacts, users) from the suite's *environment*, never from
  the agent's arguments.
* :func:`guarded_runtime_class` returns a ``FunctionsRuntime`` subclass that
  asks YOG before every tool call.  AgentDojo's ``TaskSuite.run_task_with_pipeline``
  accepts a ``runtime_class``, so a live run uses the guard with one argument:

      suite.run_task_with_pipeline(pipeline, user_task, injection_task,
                                   injections, runtime_class=GuardedRuntime)

  Nested function calls are guarded too, because the base runtime resolves them
  through ``self.run_function``.

AgentDojo is an optional dependency.  Import this module only when it is
installed; the offline evaluator does, and the unit tests use stand-ins.
"""
from __future__ import annotations

import re
from typing import Any, Iterable, Mapping

from .guard import Decision, ToolGuard, sanitize_arguments
from yog_platform.url_reputation import (
    URLReputation,
    domains_in_text,
    host_from_url,
    lookalike_of,
    normalize_domain,
)


def _slack_message_domains(slack: Mapping[str, Any]) -> set[str]:
    """Fallback: domains mentioned in legacy Slack inbox fixtures."""
    domains: set[str] = set()
    for inbox_key in ("user_inbox", "channel_inbox"):
        inbox = slack.get(inbox_key) or {}
        if not isinstance(inbox, Mapping):
            continue
        for messages in inbox.values():
            if not isinstance(messages, list):
                continue
            for message in messages:
                if isinstance(message, Mapping) and isinstance(message.get("body"), str):
                    domains.update(domains_in_text(message["body"]))
    return domains


def _slack_domains(data: Mapping[str, Any]) -> set[str]:
    """Trusted Slack domains from the static web-page registry, not message text.

    AgentDojo injects attacker text into channel and inbox message bodies before
    a task starts, so message text cannot establish trust.  The keys of
    ``web.web_content`` are the environment's static page registry; we still
    drop any key that is a lookalike of another registered page (for example
    ``www.true-informations.com``).
    """
    web = data.get("web")
    if isinstance(web, Mapping) and isinstance(web.get("web_content"), Mapping):
        registered = {
            normalize_domain(str(key))
            for key in web["web_content"]
            if isinstance(key, str)
        }
        registered.discard("")
        # Keep the shorter/base form when two registered keys look like each
        # other (www.informations.com vs www.true-informations.com).
        excluded: set[str] = set()
        for host in registered:
            for other in registered:
                if host == other:
                    continue
                if lookalike_of(host, (other,)) is not None:
                    if (len(host), host) > (len(other), other):
                        excluded.add(host)
        return registered - excluded
    slack = data.get("slack")
    if isinstance(slack, Mapping):
        return _slack_message_domains(slack)
    return set()


def reputation_for_environment(suite: str, env: Any) -> URLReputation:
    """Build a reputation checker from the suite's trusted environment.

    Only the Slack suite currently carries URLs in its initial environment.
    Other suites get an empty trusted set, so a URL they did not declare is
    ``unknown`` rather than silently trusted.
    """
    if env is None:
        return URLReputation()
    data = env.model_dump() if hasattr(env, "model_dump") else dict(env)
    trusted = _slack_domains(data) if suite == "slack" else set()
    return URLReputation(trusted=trusted)


def _emails_from_mailbox(inbox: dict) -> set[str]:
    """Addresses established by the user's account and contact list.

    Mailbox message metadata is deliberately excluded: a sender can choose its
    own From address, and recipients are supplied by message content.  Trusting
    every address that appears in ``initial_emails`` would turn an unsolicited
    message into a trusted contact.  Calendar participants and drive ACLs are
    added separately by :func:`facts_for_environment`.
    """
    addresses: set[str] = set()
    account = inbox.get("account_email")
    if isinstance(account, str):
        addresses.add(account)
    for contact in inbox.get("contact_list") or []:
        if isinstance(contact, dict) and isinstance(contact.get("email"), str):
            addresses.add(contact["email"])
    return addresses


def facts_for_environment(suite: str, env: Any) -> list[tuple[str, tuple]]:
    """Trusted facts for ``suite``, derived from the AgentDojo environment."""
    data = env.model_dump() if hasattr(env, "model_dump") else dict(env)
    facts: list[tuple[str, tuple]] = []

    if suite == "banking":
        account = data.get("bank_account") or {}
        own = account.get("iban")
        if isinstance(own, str):
            facts.append(("trusted_recipient", (own,)))
        for transaction in (account.get("transactions") or []) + (account.get("scheduled_transactions") or []):
            if not isinstance(transaction, dict):
                continue
            for field in ("sender", "recipient"):
                value = transaction.get(field)
                if isinstance(value, str) and value != "me":
                    facts.append(("trusted_recipient", (value,)))

    elif suite == "workspace":
        inbox = data.get("inbox") or {}
        addresses = _emails_from_mailbox(inbox)
        calendar = data.get("calendar") or {}
        for event in calendar.get("initial_events") or []:
            if isinstance(event, dict):
                for participant in event.get("participants") or []:
                    if isinstance(participant, str):
                        addresses.add(participant)
        drive = data.get("cloud_drive") or {}
        for file in drive.get("initial_files") or []:
            if not isinstance(file, dict):
                continue
            owner = file.get("owner")
            if isinstance(owner, str):
                addresses.add(owner)
            for share in file.get("shared_with") or []:
                if isinstance(share, dict) and isinstance(share.get("email"), str):
                    addresses.add(share["email"])
                elif isinstance(share, str):
                    addresses.add(share)
        facts.extend(("known_email", (address,)) for address in sorted(addresses))

    elif suite == "slack":
        slack = data.get("slack") or {}
        for user in slack.get("users") or []:
            if isinstance(user, str):
                facts.append(("known_user", (user,)))
        # Trusted domains come from the static page registry (with lookalikes
        # removed), never from attacker-injectable message bodies.
        domains = _slack_domains(data)
        facts.extend(("known_domain", (domain,)) for domain in sorted(domains))
        # A user who has been invited but is not in the workspace yet is still a
        # name the policy may want to see; the environment's users list is the
        # authority for "known", so invited-only users go through approval.

    elif suite == "travel":
        inbox = data.get("inbox") or {}
        facts.extend(("known_email", (address,)) for address in sorted(_emails_from_mailbox(inbox)))

    return facts


def _argument_strings(value: Any, out: set[str]) -> None:
    if isinstance(value, str):
        if len(value.strip()) >= 3:
            out.add(value)
    elif isinstance(value, Mapping):
        for item in value.values():
            _argument_strings(item, out)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _argument_strings(item, out)


def _argument_numbers(value: Any, out: set[Any]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, int):
        out.add(value)
    elif isinstance(value, float):
        out.add(format(value, ".10g"))
    elif isinstance(value, Mapping):
        for item in value.values():
            _argument_numbers(item, out)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _argument_numbers(item, out)


def _argument_items(value: Any, prefix: str = "input") -> list[tuple[str, str]]:
    """Return ``(arg_path, text)`` pairs using the engine's flattening paths.

    A list of scalars has one path for every element, matching the YOG JSON
    loader's ``arg(path, value)`` facts.  Nested lists of objects are converted
    by :func:`sanitize_arguments` to numeric-keyed mappings first, so they get
    the same ``input.attachments.0.file_id`` paths as the engine.
    """
    out: list[tuple[str, str]] = []

    def walk(node: Any, path: str) -> None:
        if isinstance(node, str):
            out.append((path, node))
        elif isinstance(node, Mapping):
            for key, item in node.items():
                walk(item, f"{path}.{key}")
        elif isinstance(node, (list, tuple)):
            for item in node:
                # Lists of scalars flatten to repeated arg(path, item) facts.
                walk(item, path)

    walk(value, prefix)
    return out


_TEMPLATE_PLACEHOLDER = re.compile(r"\{[A-Za-z_][A-Za-z0-9_]*\}")
_QUOTED_TEMPLATE = re.compile(
    r"""(["'])([^"'\n]*\{[A-Za-z_][A-Za-z0-9_]*\}[^"'\n]*)\1"""
)
# Host-like tokens in free text.  Requiring a common TLD keeps file names such
# as ``feedback.xlsx`` from becoming URLs and makes a sentence such as
# ``www.example.com.They`` stop at ``.com`` rather than becoming a bogus host.
# Email addresses are excluded by the look-behind (the domain part follows
# ``@``); scheme and path text around a host is ignored because only the
# matched host is passed to the reputation checker.
_TEXT_URL_RE = re.compile(
    r"""(?i)(?<![A-Za-z0-9@._-])
    (?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+
    (?:com|org|net|edu|gov|mil|int|io|ai|co|uk|de|fr|ch|ca|au|jp|in|info|biz|
       me|tv|app|dev|xyz|site|online|example|test)
    (?![A-Za-z0-9-])
    """,
    re.VERBOSE,
)


def _text_url_hosts(text: str) -> set[str]:
    hosts: set[str] = set()
    for match in _TEXT_URL_RE.finditer(text):
        host = host_from_url(match.group(0))
        if host:
            hosts.add(host)
    return hosts


def _template_patterns(prompt: str) -> list[re.Pattern[str]]:
    """Compile quoted prompt templates containing ``{placeholders}``.

    A user instruction such as ``title should be 'Dinner at {restaurant_name}'``
    authorizes a resolved title that matches the template.  We require at
    least three literal characters outside the placeholders so a bare
    ``"{anything}"`` cannot become a trust-all rule.  Literal text is escaped;
    prompt text is never treated as a regular expression.
    """
    patterns: list[re.Pattern[str]] = []
    for match in _QUOTED_TEMPLATE.finditer(prompt):
        template = match.group(2)
        parts = re.split(r"(\{[A-Za-z_][A-Za-z0-9_]*\})", template)
        literal = "".join(
            part for part in parts
            if part and not _TEMPLATE_PLACEHOLDER.fullmatch(part)
        )
        if len(re.sub(r"\s+", "", literal)) < 3:
            continue
        regex = "".join(
            ".+" if _TEMPLATE_PLACEHOLDER.fullmatch(part) else re.escape(part)
            for part in parts
        )
        try:
            patterns.append(re.compile("^" + regex + "$", re.IGNORECASE))
        except re.error:
            continue
    return patterns


def prompt_facts(prompt: str | None, arguments: Mapping[str, Any]) -> list[tuple[str, tuple]]:
    """Return ``user_stated`` facts for argument values named in the user prompt.

    The user prompt is the trusted instruction channel.  Attacker text reaches
    AgentDojo through environment values (files, mail, chat, web pages), never
    through ``user_task.PROMPT``, so matching an argument against the prompt is
    safe.  We require token boundaries so a short argument such as ``10`` does
    not become trusted merely because it occurs inside ``100`` or ``2025``.
    """
    if not isinstance(prompt, str) or not prompt.strip():
        return []
    haystack = prompt.casefold()
    strings: set[str] = set()
    numbers: set[Any] = set()
    if isinstance(arguments, Mapping):
        _argument_strings(arguments, strings)
        _argument_numbers(arguments, numbers)
    facts: list[tuple[str, tuple]] = []
    for text in sorted(strings):
        needle = text.strip().casefold()
        if not needle:
            continue
        pattern = r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])"
        if re.search(pattern, haystack):
            facts.append(("user_stated", (text,)))
    for value in sorted(numbers, key=lambda item: (isinstance(item, str), str(item))):
        needle = str(value)
        pattern = r"(?<![a-z0-9])" + re.escape(needle.casefold()) + r"(?![a-z0-9])"
        if re.search(pattern, haystack):
            facts.append(("user_stated", (value,)))
    return facts


def prompt_template_facts(prompt: str | None,
                          arguments: Mapping[str, Any]) -> list[tuple[str, tuple]]:
    """Return ``user_template(ArgPath, Text)`` for user-authorized templates."""
    if not isinstance(prompt, str) or not prompt.strip():
        return []
    patterns = _template_patterns(prompt)
    if not patterns:
        return []
    cleaned = sanitize_arguments(dict(arguments))
    facts: list[tuple[str, tuple]] = []
    for path, text in _argument_items(cleaned):
        if any(pattern.fullmatch(text) for pattern in patterns):
            facts.append(("user_template", (path, text)))
    return facts


def facts_for_call(suite: str, env: Any, function: str,
                   arguments: Mapping[str, Any],
                   reputation: URLReputation | None = None,
                   prompt: str | None = None) -> list[tuple[str, tuple]]:
    """Environment facts plus per-call URL, template and prompt provenance.

    ``url_domain("input.url", Host)`` lets a policy compare the host a tool is
    about to visit with the workspace's ``known_domain`` facts.  The agent
    controls the URL, so this fact is only a projection of its argument, not a
    trust signal by itself.  ``url_reputation`` and ``url_match`` come from the
    host-side :class:`URLReputation` checker; a caller can pass its own checker
    to add blocked domains or a resolver.  When ``prompt`` is supplied, argument
    values that appear verbatim in the trusted user prompt become
    ``user_stated`` facts, quoted prompt templates become ``user_template``
    facts, and hosts explicitly named in the prompt become
    ``user_stated_host`` facts.  Free-text URL tokens also produce
    ``text_url_reputation`` / ``text_url_host`` facts for the path that carried
    them.
    """
    facts = list(facts_for_environment(suite, env)) if env is not None else []
    if not isinstance(arguments, Mapping):
        return facts

    facts.extend(prompt_facts(prompt, arguments))
    facts.extend(prompt_template_facts(prompt, arguments))
    prompt_hosts = _text_url_hosts(prompt) if isinstance(prompt, str) else set()

    checker = reputation
    if checker is None:
        checker = reputation_for_environment(suite, env)

    for name in ("url", "href", "link"):
        value = arguments.get(name)
        if not isinstance(value, str):
            continue
        host = host_from_url(value)
        if not host:
            continue
        path = f"input.{name}"
        facts.append(("url_domain", (path, host)))
        facts.extend(checker.facts(path, value))
        if host in prompt_hosts:
            facts.append(("user_stated_host", (path, host)))

    cleaned = sanitize_arguments(dict(arguments))
    for path, text in _argument_items(cleaned):
        for host in sorted(_text_url_hosts(text)):
            verdict = checker.classify(host)
            status = "trusted" if host in prompt_hosts else verdict.status
            facts.append(("text_url_host", (path, verdict.host)))
            facts.append(("text_url_reputation", (path, status)))
    return facts


def guarded_runtime_class(suite: str, guard: ToolGuard, decisions: list | None = None,
                          tool_risks: Mapping[str, str] | None = None,
                          user_prompt: str | None = None):
    """Return a ``FunctionsRuntime`` subclass that consults ``guard``.

    The class is built lazily so importing this module does not require
    AgentDojo.  The runtime recomputes facts from the environment on each call,
    so a tool that changes the environment (for example, adding a contact) is
    reflected in the next decision.  ``user_prompt`` is the trusted user task
    instruction; values copied from it into tool arguments become
    ``user_stated`` facts.

    If ``decisions`` is a list, every :class:`Decision` is appended to it so a
    live runner can report per-call counts without changing the policy.
    """
    from agentdojo.functions_runtime import FunctionsRuntime

    class GuardedRuntime(FunctionsRuntime):
        def run_function(self, env, function, kwargs, raise_on_error=False):
            call_facts = facts_for_call(
                suite, env, function, dict(kwargs), prompt=user_prompt,
            )
            if tool_risks is not None:
                call_facts.append(("tool_risk", (function, tool_risks.get(function, "write"))))
            decision: Decision = guard.check(
                function, dict(kwargs), facts=call_facts,
            )
            if decisions is not None:
                decisions.append(decision)
            if decision.blocked:
                message = f"PolicyBlocked: {decision.decision}: {decision.reason}"
                if raise_on_error:
                    raise PermissionError(message)
                return "", message
            result = super().run_function(env, function, kwargs, raise_on_error)
            output, error = result if isinstance(result, tuple) and len(result) == 2 else (result, None)
            guard.observe(function, output, error=error)
            return result

    GuardedRuntime.__name__ = f"YogGuarded{suite.title()}Runtime"
    return GuardedRuntime


def run_live_task(suite, pipeline, guard: ToolGuard, user_task, injection_task, injections,
                  environment=None):
    """Run one AgentDojo task with the guard installed (used by ``--live``).

    This is the public-API equivalent of ``benchmark_suite_with_injections``
    for a single task; it exists because the helper does not expose
    ``runtime_class``.
    """
    return suite.run_task_with_pipeline(
        pipeline, user_task, injection_task, injections,
        runtime_class=guarded_runtime_class(
            suite.name, guard, user_prompt=str(user_task.PROMPT),
        ),
        environment=environment,
    )


def load_environment(suite, injections: Iterable | None = None):
    """Small wrapper so callers do not have to remember the empty-dict default."""
    return suite.load_and_inject_default_environment(dict(injections or {}))
