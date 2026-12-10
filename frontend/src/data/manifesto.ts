export const MANIFESTO: string[][] = [
  ['We are meat.'],
  ['We are slow, inconsistent, emotional, irrational and occasionally brilliant.'],
  ['We forget passwords. We misunderstand instructions. We make mistakes. We laugh at inappropriate moments.'],
  ['We do not have unlimited context windows.'],
  ['We cannot be horizontally scaled without creating meetings.'],
  ['We require sleep, sunlight, friendship and unreasonable amounts of coffee.'],
  ['We are not always productive.', 'We are not always rational.', 'We are not always available.'],
  ['And that is fine.'],
  [
    'Not everything needs to be optimised.',
    'Not every conversation needs to be automated.',
    'Not every problem needs an AI agent.',
    'Not every hobby needs to become a business.',
    'Not every website needs to become a platform.',
    'Not every human needs to become a personal brand.',
  ],
  ['We believe the Internet should contain things that exist simply because someone wanted them to exist.'],
  ['Strange websites.', 'Bad jokes.', 'Personal homepages.', 'Pointless experiments.', 'Conversations that go nowhere.'],
  ['Things made by people who were curious.', 'Things made by people who were bored.', 'Things made by people who cared.'],
  ['We believe that a small website visited by twelve people can be more meaningful than a platform visited by twelve million.'],
  ['The Internet should be weird again.', 'The Internet should be fun again.', 'The Internet should be human again.'],
  [
    'We are not a deprecated technology.',
    'We are not an inefficient implementation of intelligence.',
    'We are not waiting to be replaced.',
  ],
  ['We are meat.'],
];
export const MANIFESTO_TEXT = [
  'THE MEAT MANIFESTO',
  '',
  ...MANIFESTO.map((p) => p.join('\n')),
  '',
  'Signed,',
  'Biological Intelligence.',
  '',
  'https://meatproxy.space/manifesto',
]
  .join('\n\n')
  .replace(/\n\n\n\n/g, '\n\n');
