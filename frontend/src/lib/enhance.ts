/**
 * Progressive glue for server-rendered pages, so most forms need no bespoke JS:
 *   <form method="post" data-api="/wall" data-method="POST" data-reload>   JSON-submits fields to /api/v1/wall
 *     (method="post" is required: before this script binds, or without JS, a native GET would put fields such as
 *     passwords in the URL; tests/unit/forms.test.ts enforces it)
 *   <button data-call="DELETE /wall/12" data-confirm="Sure?">    one-shot actions
 *   <button data-call="POST /x" data-notify>                     ...that show the response message instead of reloading
 *   <button class="reaction" data-react="wall:<uuid>:relatable"> reaction toggles
 *   <button data-report="thread:<uuid>">                         opens the shared report dialog
 *   <button data-close-dialog> / <button data-print>             closes the enclosing <dialog> / prints the page
 */
import { call } from './client';
import { fill } from './format';
import type { ApiMessage } from './types';

/** Themed stand-in for alert/confirm/prompt, styled like the report dialog. Resolves to the text (or '') on OK, null on cancel/Esc. */
function ask(message: string, kind: 'alert' | 'confirm' | 'prompt' = 'alert'): Promise<string | null> {
  return new Promise((resolve) => {
    const d = document.createElement('dialog');
    d.setAttribute('aria-labelledby', 'ask-title'); // screen readers announce the heading, not just "dialog"
    d.innerHTML = `<form method="dialog" class="panel" style="border:0"><div class="bar"><span id="ask-title"></span></div><div class="body stack">
      <p style="margin:0"></p>${kind === 'prompt' ? '<textarea rows="3" maxlength="1000" aria-label="Reason"></textarea>' : ''}
      <div class="row">${kind === 'alert' ? '' : '<button class="btn" value="">Cancel</button>'}<button class="btn primary" value="ok">OK</button></div></div></form>`;
    d.querySelector('.bar span')!.textContent =
      kind === 'alert' ? 'Human error' : kind === 'confirm' ? 'Are you sure?' : 'Reason required';
    d.querySelector('p')!.textContent = message; // textContent: API messages are never parsed as HTML
    d.addEventListener('close', () => {
      const text = d.querySelector('textarea')?.value ?? '';
      resolve(d.returnValue === 'ok' ? text : null);
      d.remove();
    });
    document.body.append(d);
    d.showModal();
  });
}

function fieldValue(el: HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement): unknown {
  const type = el.dataset.type;
  if (el instanceof HTMLInputElement && el.type === 'checkbox') return el.checked;
  const v = el.value.trim();
  if (v === '' && type === 'str') return '';
  if (v === '' && (type === 'list' || type === 'lines' || type === 'links')) return [];
  if (v === '') return el.hasAttribute('data-nullable') ? null : undefined;
  if (type === 'md') return el.value; // as typed: a leading 4-space indent is a Markdown code block
  if (type === 'number' || (el instanceof HTMLInputElement && el.type === 'number')) return Number(v);
  if (type === 'list')
    return v
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
  if (type === 'json') return JSON.parse(v);
  // "Label | https://…" per line; a bare URL becomes its own label.
  if (type === 'links')
    return v
      .split('\n')
      .map((s) => s.trim())
      .filter(Boolean)
      .map((line) => {
        const i = line.indexOf('|');
        return i < 0
          ? { label: line.slice(0, 32), url: line }
          : { label: line.slice(0, i).trim().slice(0, 32), url: line.slice(i + 1).trim() };
      })
      .filter((l) => l.url); // "Blog |" with no URL would link to the page itself
  if (type === 'lines')
    return v
      .split('\n')
      .map((s) => s.trim())
      .filter(Boolean);
  if (type === 'bool') return v === 'true';
  return v;
}

function serialize(form: HTMLFormElement): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const el of Array.from(form.elements) as HTMLInputElement[]) {
    if (!el.name || el.disabled || el.dataset.skip !== undefined) continue;
    if (el.type === 'radio' && !el.checked) continue;
    const v = fieldValue(el);
    if (v === undefined) continue;
    // name="avatar.hat" builds nested objects
    const path = el.name.split('.');
    let node = out;
    for (const key of path.slice(0, -1)) node = (node[key] ??= {}) as Record<string, unknown>;
    node[path.at(-1)!] = v;
  }
  return out;
}

/** What a button acts on: its path (no method or ?on=…, so a toggle matches its flipped self), action, item, form. */
function controlKey(el: Element): string {
  const d = (el as HTMLElement).dataset;
  let body: { action?: string; target_id?: string } = {};
  try {
    body = JSON.parse(d.body ?? '{}');
  } catch {
    /* not JSON: no action or item */
  }
  const path = (d.call ?? '').split(' ').pop()!.split('?')[0];
  const form = el.closest<HTMLFormElement>('form[data-api]')?.dataset.api ?? '';
  return [path, body.action ?? '', body.target_id ?? '', d.react ?? '', form].join('|');
}

/** Re-render the page in place after an action: no full reload, no flash of fallback fonts, scroll kept. */
async function softReload(trigger?: Element) {
  try {
    const res = await fetch(location.href, { credentials: 'same-origin', headers: { accept: 'text/html' } });
    // The action emptied the last page (?page=N now 404s): show the first page instead of "not found".
    if (res.status === 404 && location.search) return void location.assign(location.pathname);
    if (!res.ok) throw new Error(String(res.status));
    const doc = new DOMParser().parseFromString(await res.text(), 'text/html');
    const focusId = document.activeElement?.id;
    // The button that started this usually has no id: remember what it does, to focus its new copy afterwards.
    const wanted = trigger ? controlKey(trigger) : '';
    // Only #main is swapped: the header keeps its bound listeners (menu, theme toggle, dropdowns); just the unread badge
    // is copied over. astro-island elements in #main hydrate themselves when connected.
    const next = doc.getElementById('main'),
      cur = document.getElementById('main');
    if (!next || !cur) throw new Error('no #main');
    cur.replaceWith(next);
    // Disconnected astro-islands unmount their Vue apps on this event (Astro raises it only for view transitions).
    document.dispatchEvent(new Event('astro:after-swap'));
    const badge = doc.getElementById('signals-link'),
      curBadge = document.getElementById('signals-link');
    if (badge && curBadge) {
      curBadge.innerHTML = badge.innerHTML;
      curBadge.toggleAttribute('aria-label', badge.hasAttribute('aria-label'));
      if (badge.hasAttribute('aria-label')) curBadge.setAttribute('aria-label', badge.getAttribute('aria-label')!);
    }
    // The focused control was usually replaced: refocus its new copy, else the main region (tabindex=-1), never body.
    if (!document.activeElement || document.activeElement === document.body) {
      // Only an exact, unique match: never a neighbour's button (say, "Approve" on the next queue item).
      const matches = wanted ? [...next.querySelectorAll<HTMLElement>('button')].filter((b) => controlKey(b) === wanted) : [];
      const again = (focusId ? document.getElementById(focusId) : null) ?? (matches.length === 1 ? matches[0] : null);
      ((again as HTMLElement | null) ?? next).focus({ preventScroll: true });
    }
    enhance(document);
  } catch {
    location.reload();
  }
}

function bindForms(root: ParentNode) {
  root.querySelectorAll<HTMLFormElement>('form[data-api]').forEach((form) => {
    if (form.dataset.bound) return;
    form.dataset.bound = '1';
    // Restamped when a person starts on a form open for over an hour (the backend refuses stamps older than a day),
    // but not sooner: the stamp must stay at least 3 s old, so reading time counts for a quick reply.
    // The page brings the server's time; time since then is added as a difference of the visitor's clock, so a clock
    // that is simply wrong cancels out (one running fast made every stamp look "from the future"). A difference of
    // Date.now(), not performance.now(): that one stops while the device sleeps.
    const loaded = Date.now();
    const stamp = (stale = 0) =>
      form.querySelectorAll<HTMLInputElement>('input[name="form_ts"]').forEach((i) => {
        i.dataset.base ??= i.value || String(loaded);
        const now = Number(i.dataset.base) + (Date.now() - loaded);
        if (!i.value || now - Number(i.value) >= stale) i.value = String(now);
      });
    stamp();
    form.addEventListener('focusin', () => stamp(3_600_000), { once: true });
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const err = form.querySelector<HTMLElement>('[data-error]');
      const ok = form.querySelector<HTMLElement>('[data-ok]');
      // Announce results to assistive technology (set here so no template can forget it).
      if (err && !err.hasAttribute('role')) err.setAttribute('role', 'alert');
      if (ok && !ok.hasAttribute('role')) ok.setAttribute('role', 'status');
      const btn = form.querySelector<HTMLButtonElement>('button[type=submit], button:not([type])');
      if (err) err.textContent = '';
      if (ok) ok.textContent = '';
      const pw = form.querySelector<HTMLInputElement>('input[name=password]');
      const confirm = form.querySelector<HTMLInputElement>('input[data-confirm-of]');
      if (
        pw &&
        confirm &&
        confirm.value !== form.querySelector<HTMLInputElement>(`input[name=${confirm.dataset.confirmOf}]`)?.value
      ) {
        if (err) err.textContent = 'Passwords do not match. Humans, eh.';
        return;
      }
      if (form.dataset.confirm && (await ask(form.dataset.confirm, 'confirm')) === null) return;
      const label = btn?.textContent;
      if (btn) {
        btn.disabled = true;
        if (form.dataset.busy) btn.textContent = form.dataset.busy;
      }
      try {
        const body = serialize(form);
        const path = fill(form.dataset.api!, body);
        const res = await call<ApiMessage>(
          form.dataset.method || 'POST',
          path,
          form.dataset.nobody !== undefined ? undefined : body,
        );
        // Redirects are filled from the API response only, never from submitted fields (a crafted ?next= could
        // otherwise template the password into the URL).
        if (form.dataset.redirect) return void (location.href = fill(form.dataset.redirect, res));
        if (form.dataset.reload !== undefined) return void (await softReload(btn ?? undefined));
        if (ok) ok.textContent = res.message_text || res.message || form.dataset.success || 'Saved.';
        if (form.dataset.reset !== undefined) form.reset();
        form.dispatchEvent(new CustomEvent('mp:done', { detail: res }));
      } catch (e) {
        if (err) err.textContent = (e as Error).message;
      } finally {
        if (btn) {
          btn.disabled = false;
          if (form.dataset.busy && label) btn.textContent = label;
        }
      }
    });
  });
}

function bindCalls(root: ParentNode) {
  root.querySelectorAll<HTMLButtonElement>('[data-call]').forEach((b) => {
    if (b.dataset.bound) return;
    b.dataset.bound = '1';
    b.addEventListener('click', async () => {
      if (b.dataset.confirm && (await ask(b.dataset.confirm, 'confirm')) === null) return;
      let reason: string | null | undefined;
      if (b.dataset.reason !== undefined) {
        reason = await ask(b.dataset.reason || 'Reason (recorded in the moderation log):', 'prompt');
        if (reason === null) return;
      }
      const [method, path] = b.dataset.call!.split(' ');
      let body = b.dataset.body ? JSON.parse(b.dataset.body) : undefined;
      if (reason !== undefined) body = { ...(body ?? {}), reason };
      b.disabled = true;
      try {
        const res = await call<ApiMessage>(method!, path!, body);
        if (b.dataset.notify !== undefined) {
          b.disabled = false;
          void ask(res?.message || 'Done.');
        } else if (b.dataset.redirect) location.href = b.dataset.redirect;
        else await softReload(b);
      } catch (e) {
        void ask((e as Error).message);
        b.disabled = false;
      }
    });
  });
}

function bindReactions(root: ParentNode) {
  root.querySelectorAll<HTMLButtonElement>('button[data-react]').forEach((b) => {
    if (b.dataset.bound) return;
    b.dataset.bound = '1';
    b.addEventListener('click', async () => {
      if (b.getAttribute('aria-busy') === 'true') return; // a double click must not toggle twice
      b.setAttribute('aria-busy', 'true');
      const [target_type, target_id, kind] = b.dataset.react!.split(':');
      const on = b.getAttribute('aria-pressed') !== 'true';
      const count = b.querySelector('.n');
      try {
        const res = await call<{ changed?: boolean }>(on ? 'POST' : 'DELETE', '/reactions', { target_type, target_id, kind });
        b.setAttribute('aria-pressed', String(on));
        // changed=false: another tab already did it, so the count on screen is already right.
        if (count && res.changed !== false)
          count.textContent = String(Math.max(0, Number(count.textContent || 0) + (on ? 1 : -1)));
        // Keep the visible row in sync without a reload: picked reactions join it, ones back at 0 return to "+ React".
        const more = b.closest('[aria-label="Reactions"]')?.querySelector<HTMLDetailsElement>('details.react-more');
        if (more && on && more.contains(b)) {
          more.before(b);
          more.open = false;
        } else if (more && !on && count?.textContent === '0') more.querySelector('.reactions')!.append(b);
      } catch (e) {
        void ask((e as Error).message);
      } finally {
        b.removeAttribute('aria-busy');
      }
    });
  });
}

function bindReports(root: ParentNode) {
  const dialog = document.getElementById('report-dialog') as HTMLDialogElement | null;
  if (!dialog) return;
  root.querySelectorAll<HTMLButtonElement>('[data-report]').forEach((b) => {
    if (b.dataset.bound) return;
    b.dataset.bound = '1';
    b.addEventListener('click', () => {
      const [type, id] = b.dataset.report!.split(':');
      (dialog.querySelector('[name=target_type]') as HTMLInputElement).value = type!;
      (dialog.querySelector('[name=target_id]') as HTMLInputElement).value = id!;
      dialog.querySelector<HTMLElement>('[data-ok]')!.textContent = '';
      dialog.querySelector<HTMLElement>('[data-error]')?.replaceChildren(); // a previous report's error or note
      dialog.querySelectorAll<HTMLTextAreaElement>('textarea').forEach((t) => (t.value = ''));
      dialog.showModal();
    });
  });
}

// Instead of inline onclick="…": the CSP allows only hashed scripts, and inline event handlers cannot be hashed.
function bindSmall(root: ParentNode) {
  root.querySelectorAll<HTMLElement>('[data-close-dialog], [data-print]').forEach((b) => {
    if (b.dataset.bound) return;
    b.dataset.bound = '1';
    b.addEventListener('click', () => (b.dataset.print !== undefined ? window.print() : b.closest('dialog')?.close()));
  });
}

/** <a data-read="<signal id>">: following a signal's link marks it read (else the badge keeps counting it). */
function bindRead(root: ParentNode) {
  root.querySelectorAll<HTMLAnchorElement>('a[data-read]').forEach((a) => {
    if (a.dataset.bound) return;
    a.dataset.bound = '1';
    a.addEventListener('click', (e) => {
      const mark = call('PATCH', `/signals/${a.dataset.read}`, { read: true }).catch(() => {});
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button !== 0) return; // new tab, download: browser's job
      e.preventDefault();
      // Navigate once marked, but never wait more than a moment for a slow API.
      void Promise.race([mark, new Promise((r) => setTimeout(r, 800))]).then(() => location.assign(a.href));
    });
  });
}

export function enhance(root: ParentNode = document) {
  bindForms(root);
  bindCalls(root);
  bindReactions(root);
  bindReports(root);
  bindSmall(root);
  bindRead(root);
}
