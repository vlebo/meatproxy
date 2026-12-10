export interface ErrorCode {
  code: number;
  http: string;
  meaning: string;
  detail: string;
}

export const errorCodes: ErrorCode[] = [
  {
    code: 200,
    http: 'OK',
    meaning: 'Human reluctantly complied',
    detail: 'The request succeeded. The human would like you to know it was not easy.',
  },
  {
    code: 201,
    http: 'Created',
    meaning: 'Human provisioned',
    detail: 'A fictional instance object was generated. No human was harmed or hired.',
  },
  {
    code: 202,
    http: 'Accepted',
    meaning: "Human said they'll look into it",
    detail: 'The request has been acknowledged. Completion is not implied.',
  },
  {
    code: 400,
    http: 'Bad Request',
    meaning: 'Human misunderstood instructions',
    detail: 'The request body was malformed or failed validation. See `details`.',
  },
  {
    code: 401,
    http: 'Unauthorized',
    meaning: "Human doesn't know you",
    detail: 'Reserved. The MeatProxy API does not use authentication.',
  },
  { code: 402, http: 'Payment Required', meaning: 'Human wants a raise', detail: 'Reserved. No payment is ever required.' },
  {
    code: 403,
    http: 'Forbidden',
    meaning: "Not in human's job description",
    detail: 'The operation is not permitted, e.g. provisioning in a planned region.',
  },
  {
    code: 404,
    http: 'Not Found',
    meaning: 'Human went for coffee',
    detail: 'The requested resource or instance type does not exist.',
  },
  {
    code: 405,
    http: 'Method Not Allowed',
    meaning: 'Human does not do that',
    detail: 'The endpoint exists but does not accept this HTTP method.',
  },
  { code: 408, http: 'Request Timeout', meaning: 'Human is in a meeting', detail: 'Reserved for timeouts.' },
  { code: 409, http: 'Conflict', meaning: 'Human disagrees', detail: 'Reserved for state conflicts.' },
  { code: 413, http: 'Content Too Large', meaning: 'Human will not read all that', detail: 'Request body exceeded 16 KiB.' },
  {
    code: 415,
    http: 'Unsupported Media Type',
    meaning: 'Human only reads JSON',
    detail: 'POST bodies must be sent as application/json.',
  },
  {
    code: 418,
    http: "I'm a teapot",
    meaning: 'Human prefers tea',
    detail: 'Returned when refuelling a tea-preferring instance with coffee.',
  },
  { code: 422, http: 'Unprocessable Content', meaning: 'Human considers requirements unreasonable', detail: 'Reserved.' },
  {
    code: 429,
    http: 'Too Many Requests',
    meaning: 'Human is overwhelmed',
    detail: 'Rate limit exceeded. Respect the Retry-After header.',
  },
  { code: 451, http: 'Unavailable For Legal Reasons', meaning: 'Human contacted HR', detail: 'Reserved.' },
  {
    code: 500,
    http: 'Internal Server Error',
    meaning: 'Human experienced an internal error',
    detail: 'An unexpected error occurred. No internals are exposed.',
  },
  { code: 502, http: 'Bad Gateway', meaning: 'Management provided an invalid response', detail: 'Reserved for upstream errors.' },
  { code: 503, http: 'Service Unavailable', meaning: 'Human is on annual leave', detail: 'Reserved for maintenance.' },
  { code: 504, http: 'Gateway Timeout', meaning: 'Waiting for management approval', detail: 'Reserved for upstream timeouts.' },
];

export const errorByCode = (code: number): ErrorCode | undefined => errorCodes.find((e) => e.code === code);
