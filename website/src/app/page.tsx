const links = [
  {
    label: "GitHub repository",
    href: "https://github.com/yog-AGuardrailSystem/yog_engine",
    description: "Source, policies, tests, and release notes.",
  },
  {
    label: "Quickstart",
    href: "https://github.com/yog-AGuardrailSystem/yog_engine/blob/main/docs/QUICKSTART.md",
    description: "Compile a policy and evaluate tool-call requests locally.",
  },
  {
    label: "Security policy",
    href: "https://github.com/yog-AGuardrailSystem/yog_engine/blob/main/SECURITY.md",
    description: "Threat model, reporting process, and security invariants.",
  },
  {
    label: "Documentation",
    href: "https://github.com/yog-AGuardrailSystem/yog_engine/tree/main/docs",
    description: "Specification, platform support, benchmarks, and integration guides.",
  },
];

const decisions = [
  { name: "ALLOW", detail: "The request matches an explicit policy rule." },
  { name: "DENY", detail: "No rule permits it, a deny rule matches, or evaluation fails closed." },
  { name: "REQUIRE_APPROVAL", detail: "A human must confirm the action before it proceeds." },
];

export default function Home() {
  return (
    <main className="flex-1 bg-zinc-950 text-zinc-100">
      <div className="mx-auto flex max-w-5xl flex-col gap-20 px-6 py-20 sm:px-10">
        <header className="flex flex-col gap-6">
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-emerald-400">
            YOG Engine
          </p>
          <h1 className="max-w-3xl text-4xl font-semibold tracking-tight text-white sm:text-6xl">
            Deterministic policy enforcement for AI-agent tool calls.
          </h1>
          <p className="max-w-2xl text-lg leading-8 text-zinc-300">
            YOG is a small, self-hosted policy decision point for agent authorization.
            Policies are written in YOG, compiled to a C11 engine, and evaluated at the
            boundary before a tool call executes.
          </p>
          <div className="flex flex-wrap gap-3">
            <a
              className="rounded-full bg-emerald-400 px-5 py-3 text-sm font-semibold text-zinc-950 transition-colors hover:bg-emerald-300"
              href="https://github.com/yog-AGuardrailSystem/yog_engine"
            >
              View on GitHub
            </a>
            <a
              className="rounded-full border border-zinc-700 px-5 py-3 text-sm font-semibold text-zinc-100 transition-colors hover:border-zinc-500 hover:bg-zinc-900"
              href="https://github.com/yog-AGuardrailSystem/yog_engine/blob/main/docs/QUICKSTART.md"
            >
              Read the quickstart
            </a>
          </div>
        </header>

        <section aria-labelledby="decisions-heading" className="flex flex-col gap-6">
          <h2 id="decisions-heading" className="text-2xl font-semibold text-white">
            One decision before every call
          </h2>
          <div className="grid gap-4 sm:grid-cols-3">
            {decisions.map((decision) => (
              <div
                key={decision.name}
                className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-5"
              >
                <p className="font-mono text-sm font-semibold text-emerald-400">
                  {decision.name}
                </p>
                <p className="mt-3 text-sm leading-6 text-zinc-300">{decision.detail}</p>
              </div>
            ))}
          </div>
        </section>

        <section aria-labelledby="features-heading" className="flex flex-col gap-6">
          <h2 id="features-heading" className="text-2xl font-semibold text-white">
            Built for auditable enforcement
          </h2>
          <div className="grid gap-5 sm:grid-cols-2">
            <div className="rounded-2xl border border-zinc-800 p-5">
              <h3 className="font-semibold text-white">Deterministic decisions</h3>
              <p className="mt-2 text-sm leading-6 text-zinc-300">
                The C engine and the Python reference interpreter share the same policy
                semantics, conformance cases, and differential checks.
              </p>
            </div>
            <div className="rounded-2xl border border-zinc-800 p-5">
              <h3 className="font-semibold text-white">Fail closed by default</h3>
              <p className="mt-2 text-sm leading-6 text-zinc-300">
                Missing facts, malformed requests, engine failures, and timeouts never
                produce an ALLOW decision.
              </p>
            </div>
            <div className="rounded-2xl border border-zinc-800 p-5">
              <h3 className="font-semibold text-white">Policy as code</h3>
              <p className="mt-2 text-sm leading-6 text-zinc-300">
                Express tool allow-lists, argument constraints, taint checks, and approval
                requirements in versioned policy files with tests and traces.
              </p>
            </div>
            <div className="rounded-2xl border border-zinc-800 p-5">
              <h3 className="font-semibold text-white">Open source</h3>
              <p className="mt-2 text-sm leading-6 text-zinc-300">
                Apache-2.0 licensed, self-hosted, and built around a frozen C ABI and a
                transparent verification workflow.
              </p>
            </div>
          </div>
        </section>

        <section aria-labelledby="links-heading" className="flex flex-col gap-6">
          <h2 id="links-heading" className="text-2xl font-semibold text-white">
            Explore YOG
          </h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {links.map((link) => (
              <a
                key={link.href}
                className="rounded-2xl border border-zinc-800 p-5 transition-colors hover:border-emerald-500/60 hover:bg-zinc-900"
                href={link.href}
              >
                <h3 className="font-semibold text-white">{link.label}</h3>
                <p className="mt-2 text-sm leading-6 text-zinc-400">{link.description}</p>
              </a>
            ))}
          </div>
        </section>

        <footer className="border-t border-zinc-800 pt-8 text-sm text-zinc-500">
          YOG Engine · Apache-2.0 · Built for AI-agent tool authorization.
        </footer>
      </div>
    </main>
  );
}
