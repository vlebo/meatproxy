import { describe, expect, it } from 'vitest';
import { calculate as meeting, validate as vMeeting, commentary } from '../../src/lib/lab/meeting';
import { calculate as uptime, validate as vUptime } from '../../src/lib/lab/uptime';
import { translate, FALLBACK_CORPORATE } from '../../src/lib/lab/translator';
import { accuracy, classify } from '../../src/lib/lab/bench';
import { assess } from '../../src/lib/lab/airisk';
import { certify } from '../../src/lib/lab/captcha';
import { diagnose, QUESTIONS } from '../../src/lib/lab/intake';
import { avatarSvg, resolve } from '../../src/lib/avatar';
import { buttonSvg, BUTTONS } from '../../src/data/buttons';

describe('meeting cost', () => {
  it('does real arithmetic', () => {
    const r = meeting({ participants: 8, minutes: 60, hourly: 75, perWeek: 4, weeks: 52 });
    expect(r.perMeeting).toBe(600);
    expect(r.perYear).toBe(124800);
    expect(r.hoursPerYear).toBe(1664);
    expect(r.workingDays).toBe(208);
    expect(commentary(r)).toMatch(/incinerator/);
  });
  it('validates', () => {
    expect(vMeeting({ participants: 0, minutes: 30, hourly: 1, perWeek: 1, weeks: 1 })).toMatch(/Participants/);
    expect(vMeeting({ participants: 2, minutes: 30, hourly: 1, perWeek: 1, weeks: 1 })).toBeNull();
  });
});

describe('uptime', () => {
  const base = {
    sleep: 8,
    work: 8,
    meetings: 2,
    lunch: 1,
    coffeeBreaks: 2,
    coffeeMinutes: 15,
    procrastination: 1,
    daysPerWeek: 5,
  };
  it('computes focused time without double counting', () => {
    const r = uptime(base);
    expect(r.theoreticalAvailability).toBeCloseTo(66.67, 1);
    expect(r.focusedHoursDay).toBe(4.5);
    expect(r.maintenanceWindow).toBe('23:00–07:00');
  });
  it('rejects impossible days', () => {
    expect(vUptime({ ...base, sleep: 16, work: 9 })).toMatch(/24 hours/);
    expect(vUptime({ ...base, meetings: 9 })).toMatch(/cannot exceed/);
    expect(vUptime(base)).toBeNull();
  });
});

describe('translator', () => {
  it('translates both ways', () => {
    expect(translate("Let's circle back on the quick sync", 'corporate-to-human').output).toBe(
      "I don't want to deal with this now on the unexpected meeting",
    );
    expect(translate('the easy part', 'human-to-corporate').output).toBe('low-hanging fruit');
  });
  it('admits defeat honestly', () => {
    expect(translate('hello world', 'corporate-to-human').matched).toEqual([]);
    expect(FALLBACK_CORPORATE('lunch')).toContain('"lunch"');
  });
});

describe('scoring', () => {
  it('bench', () => {
    expect(classify({}).name).toBe('Experimental Firmware');
    expect(classify({ reactionMs: 200, memorySpan: 9, wpm: 90, accuracy: 1, patternCorrect: 6, attentionHits: 10 }).name).toBe(
      'Caffeine-Optimised Human',
    );
  });
  it('ai risk is bounded', () => {
    const lo = assess({
      job: 'x',
      meetings: 0,
      coffee: 0,
      spreadsheets: 0,
      physical: 10,
      dns: 10,
      itDepends: 10,
      responsibility: 10,
      jars: 10,
    });
    const hi = assess({
      job: 'Middle management',
      meetings: 10,
      coffee: 0,
      spreadsheets: 10,
      physical: 0,
      dns: 0,
      itDepends: 0,
      responsibility: 0,
      jars: 0,
    });
    expect(lo.risk).toBe(3);
    expect(hi.risk).toBe(97);
  });
  it('captcha', () => expect(certify(8).level).toBe('Suspiciously Human'));
  it('meat proxy intake: level spans 0..5 and blames the job when the job answers dominate', () => {
    const none = QUESTIONS.map(() => 0);
    expect(diagnose(none).level).toBe(0);
    expect(diagnose(QUESTIONS.map(() => 2)).level).toBe(5);
    expect(diagnose(QUESTIONS.map(() => 2)).symptoms).toHaveLength(3);
    const job = [...none];
    job[2] = 2;
    job[5] = 2;
    expect(diagnose(job).cause).toMatch(/the job/);
    expect(diagnose([2, 2, 0, 0, 0, 0, 0, 0]).cause).toMatch(/the era/);
    expect(diagnose([9, -3, NaN, 1, 1, 1, 1, 1]).score).toBe(7); // clamped
  });
});

describe('assets', () => {
  it('avatars are deterministic and respect choices', () => {
    expect(avatarSvg({ seed: 'kp' })).toBe(avatarSvg({ seed: 'kp' }));
    expect(resolve({ seed: 'kp', hat: 4 }).hat).toBe(4);
    expect(avatarSvg({ seed: 'a"><script>' }, 32, 'x"><script>')).not.toContain('<script>');
  });
  it('buttons are 88x31 svgs', () => {
    for (const b of BUTTONS) expect(buttonSvg(b)).toContain('width="88" height="31"');
  });
});

describe('lab edge cases (2026-12-02 audit)', () => {
  it('scores one missed letter as one letter, not the rest of the line', () => {
    const s = 'the quick biological node';
    expect(accuracy(s.slice(1) + 'x', s)).toBeGreaterThan(0.9);
    expect(accuracy(s, s)).toBe(1);
    expect(accuracy('', s)).toBe(0);
  });

  it('never shows minute 60 in the maintenance window', () => {
    const base = {
      sleep: 7.005,
      work: 8,
      meetings: 1,
      lunch: 1,
      coffeeBreaks: 2,
      coffeeMinutes: 10,
      procrastination: 1,
      daysPerWeek: 5,
    };
    expect(uptime(base).maintenanceWindow).toBe('00:00–07:00');
    expect(uptime({ ...base, sleep: 7.5 }).maintenanceWindow).toBe('23:30–07:00');
  });

  it('treats an emptied field as an error, not as zero', () => {
    const m = { participants: 4, minutes: 30, hourly: 50, perWeek: 2, weeks: 46, currency: 'EUR' }; // as MeetingCost.vue passes it
    expect(vMeeting(m)).toBeNull();
    expect(vMeeting({ ...m, weeks: '' as unknown as number })).toMatch(/Fill in/);
    const u = {
      sleep: 7,
      work: 8,
      meetings: 1,
      lunch: 1,
      coffeeBreaks: 2,
      coffeeMinutes: 10,
      procrastination: 1,
      daysPerWeek: 5,
    };
    expect(vUptime({ ...u, coffeeMinutes: '' as unknown as number })).toBe('Fill in every field with zero or more.');
  });

  it('translates text typed with curly apostrophes', () => {
    const straight = translate("Let's circle back after the quick sync.", 'corporate-to-human').output;
    expect(translate('Let’s circle back after the quick sync.', 'corporate-to-human').output).toBe(straight);
  });
});
