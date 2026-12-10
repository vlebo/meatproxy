import type { APIRoute } from 'astro';
import { actionSchemas, HUMAN_ID } from '~/lib/api/humans';
import { error, json, methodNotAllowed, readJson } from '~/lib/api/respond';

export const prerender = false;

type Action = keyof typeof actionSchemas;
// hasOwn, not `in`: `in` is also true for inherited names such as toString and constructor (a 500, not a 404).
const isAction = (a: string): a is Action => Object.hasOwn(actionSchemas, a);

export const POST: APIRoute = async ({ params, request }) => {
  const id = params.id ?? '';
  const action = params.action ?? '';
  if (!isAction(action)) return error(404, `Unknown action "${action.slice(0, 40)}". Supported: coffee, sleep, meeting.`);
  if (!HUMAN_ID.test(id)) return error(400, 'Invalid human id. Expected the format meat_xxxxx (5 hex characters).');

  // An empty body is allowed: all fields have defaults. Any body, though, must be JSON (readJson answers 415 otherwise).
  const hasBody = Number(request.headers.get('content-length') ?? '0') > 0 || request.headers.has('transfer-encoding');
  const parsed = hasBody ? await readJson(request, actionSchemas[action]) : { data: actionSchemas[action].parse({}) };
  if ('response' in parsed) return parsed.response;
  const note = 'Stateless simulation: this human was not looked up and nothing was persisted.';

  switch (action) {
    case 'coffee': {
      const d = parsed.data as { cups: number; type: string };
      if (d.type === 'tea') return error(418, 'Human prefers tea, but this endpoint only serves coffee. Ironically.');
      const level = Math.min(100, 12 + d.cups * (d.type === 'espresso' ? 30 : d.type === 'decaf' ? 2 : 20));
      return json({
        id,
        action,
        result: 'Human reluctantly complied',
        caffeine_level: level,
        jitter: level > 90,
        note,
        simulated: true,
      });
    }
    case 'sleep': {
      const d = parsed.data as { hours: number };
      return json(
        {
          id,
          action,
          result: "Human said they'll look into it",
          maintenance_hours: d.hours,
          dreams: d.hours >= 6 ? 'possible' : 'unlikely',
          note,
          simulated: true,
        },
        202,
      );
    }
    case 'meeting': {
      const d = parsed.data as { topic: string; minutes: number };
      return json({
        id,
        action,
        topic: d.topic,
        minutes: d.minutes,
        productivity_impact: `-${Math.min(100, Math.round(d.minutes * 1.4))}%`,
        follow_up_meeting_scheduled: d.minutes >= 30,
        outcome: 'This could have been an email.',
        note,
        simulated: true,
      });
    }
  }
};

export const ALL: APIRoute = () => methodNotAllowed('POST');
