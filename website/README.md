# YOG website

Static Next.js site for the YOG organization. It links to the repository,
quickstart, documentation, and security policy without making benchmark or
deployment claims beyond the source repository.

## Development

Requirements: Node.js 20+ and npm.

```bash
cd website
npm ci
npm run dev
```

Open http://localhost:3000.

## Checks

```bash
npm run lint
npm run typecheck
npm run build
```

The site is a normal Next.js App Router project under `website/`. Keep direct
dependency versions pinned in `package.json` and `package-lock.json`.
