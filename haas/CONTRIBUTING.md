# Contributing to MeatProxy

Thank you for volunteering your biological compute.

## What we welcome

- New human instance types (`src/data/instances.ts`)
- Fictional infrastructure incidents (`src/data/incidents.ts`)
- Documentation (`src/content/docs/docs/`)
- Easter eggs
- Benchmark categories (`src/data/benchmarks.ts`)
- API error descriptions (`src/data/error-codes.ts`)
- Terminal commands (`src/lib/terminal/commands.ts`)
- Accessibility improvements
- Bug fixes

## Tone

Keep it deadpan. Write like a real cloud provider's documentation and let the absurdity come from applying accurate
technical language to humans. Roughly 90% professional, 10% absurd.

- Don't explain the joke. Don't use exclamation marks or emoji for emphasis.
- Vary the humour: infrastructure, management, AI, biology, workplace. There are enough coffee jokes.
- Satirise the commodification of labour, never the dignity of individual people.
- No jokes about real, named people. No discriminatory jokes. No attacks on real companies.
- Fictional claims must stay clearly fictional. Don't make the site claim a real certification, product or package.

## Development

```bash
nvm use            # Node 24 (see .nvmrc)
npm ci
npm run dev        # http://localhost:4321
```

Before opening a pull request:

```bash
npm run format
npm run lint
npm run check
npm test
npm run build && npx playwright test
```

Content lives in `src/data/` and `src/content/docs/`; pages and components only present it. New logic in
`src/lib/` (simulation, pricing, terminal, API) needs a unit test in `tests/unit/`.

## Pull requests

Small and focused, please. Describe what changed and, if it's a joke, resist explaining it in the PR description too.
