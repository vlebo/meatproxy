// Who runs this instance, for the privacy notice and terms. Runtime server settings, like site.ts. Every fork or
// self-hosted instance must set its own: the placeholders make a missing value obvious on the pages, and
// `astro build` warns about each unset variable (astro.config.mjs).
const env: Record<string, string | undefined> = typeof process === 'undefined' ? {} : process.env;

export const OPERATOR_ENV = {
  name: 'PUBLIC_OPERATOR_NAME', // legal name of the data controller, e.g. "Example Ltd"
  address: 'PUBLIC_OPERATOR_ADDRESS', // its postal address
  jurisdiction: 'PUBLIC_OPERATOR_JURISDICTION', // country whose law applies, e.g. "Germany"
  authority: 'PUBLIC_DATA_AUTHORITY', // lead data protection authority, e.g. "the Berlin Data Protection Commissioner"
  authorityUrl: 'PUBLIC_DATA_AUTHORITY_URL', // its website (optional)
  hosting: 'PUBLIC_HOSTING_PROVIDER', // where the site and database run, e.g. "Example GmbH servers in Frankfurt, Germany"
  mail: 'PUBLIC_MAIL_PROVIDER', // who sends the email, e.g. "Example Mail, Inc. (USA), from its EU region"
  transfers: 'PUBLIC_DATA_TRANSFERS', // safeguards for transfers outside the EEA (optional sentence)
} as const;

const OPTIONAL = new Set(['authorityUrl', 'transfers']);
const get = (key: keyof typeof OPERATOR_ENV) =>
  env[OPERATOR_ENV[key]] || (OPTIONAL.has(key) ? '' : `[${OPERATOR_ENV[key]} not configured]`);

export const OPERATOR = {
  name: env.PUBLIC_OPERATOR_NAME || 'Operator name not configured',
  address: get('address'),
  jurisdiction: get('jurisdiction'),
  authority: get('authority'),
  authorityUrl: get('authorityUrl'),
  hosting: get('hosting'),
  mail: get('mail'),
  transfers: get('transfers'),
};

/** Required operator variables that are not set. */
export const missingOperatorEnv = () =>
  Object.entries(OPERATOR_ENV)
    .filter(([k, v]) => !OPTIONAL.has(k) && !env[v])
    .map(([, v]) => v);
