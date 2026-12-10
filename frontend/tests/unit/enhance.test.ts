// @vitest-environment happy-dom
// @vitest-environment-options { "url": "http://site.test/wall" }
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { enhance } from '../../src/lib/enhance';

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });
const settle = () => new Promise((r) => setTimeout(r, 0));
let f: ReturnType<typeof vi.fn<(url: string, init?: RequestInit) => Promise<Response>>>;
const reply = (...replies: Response[]) => {
  f = vi.fn(async () => replies.shift() ?? json(200, {}));
  vi.stubGlobal('fetch', f);
};

function mount(form: string) {
  document.body.innerHTML = `<main id="main" tabindex="-1">${form}</main>`;
  enhance(document);
  return document.querySelector('form')!;
}
const submit = async (form: HTMLFormElement) => {
  form.dispatchEvent(new Event('submit', { cancelable: true }));
  for (let i = 0; i < 5; i++) await settle();
};

beforeEach(() => (document.cookie = 'mp_csrf=tok'));
afterEach(() => vi.unstubAllGlobals());

describe('enhanced forms', () => {
  it('posts typed fields as JSON with the CSRF header and announces success', async () => {
    reply(json(200, { message: 'Transmitted.' }));
    const form = mount(`<form method="post" data-api="/wall" data-method="POST">
      <input name="body" value=" hi "><input name="n" type="number" value="3"><input name="tags" data-type="list" value="a, b">
      <input name="avatar.hat" value="2"><input name="ok" type="checkbox" checked><input name="empty" value="">
      <p data-ok></p><p data-error></p><button>Send</button></form>`);
    await submit(form);
    const [url, init] = f.mock.calls[0]!;
    expect(url).toBe('/api/v1/wall');
    expect(new Headers(init!.headers).get('x-csrf-token')).toBe('tok');
    expect(JSON.parse(String(init!.body))).toEqual({ body: 'hi', n: 3, tags: ['a', 'b'], avatar: { hat: '2' }, ok: true });
    const ok = form.querySelector('[data-ok]')!;
    expect([ok.textContent, ok.getAttribute('role')]).toEqual(['Transmitted.', 'status']);
  });

  it('shows the API error in an alert and re-enables the button', async () => {
    reply(json(422, { detail: 'Too many links.' }));
    const form = mount(
      `<form method="post" data-api="/wall"><input name="body" value="x"><p data-error></p><button>Send</button></form>`,
    );
    await submit(form);
    const err = form.querySelector('[data-error]')!;
    expect([err.textContent, err.getAttribute('role')]).toEqual(['Too many links.', 'alert']);
    expect(form.querySelector('button')!.disabled).toBe(false);
  });

  it('stops on mismatched passwords without calling the API', async () => {
    reply();
    const form = mount(`<form method="post" data-api="/auth/register"><input name="password" value="a">
      <input name="password2" data-confirm-of="password" data-skip value="b"><p data-error></p><button>Join</button></form>`);
    await submit(form);
    expect(f).not.toHaveBeenCalled();
    expect(form.querySelector('[data-error]')!.textContent).toMatch(/do not match/);
  });

  it('soft-reloads #main after data-reload and lets removed islands unmount', async () => {
    reply(
      json(200, {}),
      new Response('<html><body><main id="main" tabindex="-1"><p id="fresh">new</p></main></body></html>', { status: 200 }),
    );
    const swapped = vi.fn();
    document.addEventListener('astro:after-swap', swapped);
    const form = mount(
      `<form method="post" data-api="/wall" data-reload><input name="body" value="x"><button>Send</button></form>`,
    );
    await submit(form);
    expect(f.mock.calls[1]![0]).toBe('http://site.test/wall');
    expect(document.getElementById('fresh')).not.toBeNull();
    expect(swapped).toHaveBeenCalledTimes(1);
  });
});
