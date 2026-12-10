import { describe, expect, it } from 'vitest';
import { createState, tick } from '~/lib/simulation/engine';
import { run, tokenize } from '~/lib/terminal/commands';

const ctx = () => ({ state: createState(5), now: 1_700_000_000_000, random: () => 0.9 });

describe('terminal', () => {
  it('tokenizes and truncates input', () => {
    expect(tokenize('  instances   list ')).toEqual(['instances', 'list']);
    expect(tokenize('x'.repeat(500))[0]).toHaveLength(200);
  });

  it('supports the meatctl prefix', () => {
    const c = ctx();
    expect(run('meatctl version', c).lines[0]).toMatch(/meatctl/);
    expect(run('meatctl instances list', c).lines[0]).toMatch(/No instances/);
  });

  it('provisions, lists, describes and operates instances', () => {
    const c = ctx();
    const p = run('instances provision h3.devops --region home-office-1', c);
    expect(p.changed).toBe(true);
    const id = c.state.instances[0]!.id;
    expect(run('instances list', c).lines.join('\n')).toContain(id);
    expect(run(`instances describe ${id}`, c).lines.join('\n')).toMatch(/h3\.devops[\s\S]*home-office-1/);
    tick(c.state, c.now);
    tick(c.state, c.now);
    expect(run(`instances coffee ${id}`, c).changed).toBe(true);
    expect(run(`instances sleep ${id}`, c).lines[0]).toMatch(/Sleeping/);
    expect(run(`instances wake ${id}`, c).lines[0]).toMatch(/Running/);
    expect(run(`instances decommission ${id}`, c).lines[0]).toMatch(/Decommissioned/);
  });

  it('reports errors safely', () => {
    const c = ctx();
    expect(run('instances describe meat-0000', c).lines[0]).toMatch(/not found/);
    expect(run('instances provision h9.robot', c).lines[0]).toMatch(/error/);
    expect(run('instances provision h2.standard --region moon-1', c).lines[0]).toMatch(/error/);
    expect(run('rm -rf /', c).lines[0]).toMatch(/Permission denied/);
    expect(run('frobnicate', c).lines[0]).toMatch(/command not found/);
  });

  it.each([
    ['sudo', 'Permission denied. Please contact your manager.'],
    ['kubectl get humans', 'error: humanity is not a Kubernetes resource (yet).'],
    ['terraform destroy', 'Error: HR policy prevents this operation.'],
    ['vim', 'You have entered a permanent maintenance window.'],
    ['coffee', 'Caffeine supply replenished.'],
    ['exit', 'There is no escape from enterprise infrastructure.'],
  ])('easter egg: %s', (cmd, out) => {
    expect(run(cmd, ctx()).lines[0]).toBe(out);
  });

  it('clears and shows help', () => {
    expect(run('clear', ctx()).clear).toBe(true);
    expect(run('help', ctx()).lines.join('\n')).toMatch(/instances provision/);
  });
});

describe('fleet coffee', () => {
  it('only claims a refuel when an instance actually took coffee', () => {
    const c = ctx();
    run('instances provision h3.devops', c); // still provisioning: coffee is refused
    const r = run('coffee', c);
    expect(r.lines[0]).toMatch(/No instance could take coffee/);
    expect(r.changed).toBeFalsy();
  });
});
