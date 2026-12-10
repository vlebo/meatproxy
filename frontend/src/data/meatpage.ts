// MeatPages presets. Keys must match backend/app/core/catalog.py (PAGE_*); styles live in styles/meatpage.css.
export const PAGE_THEMES = [
  ['site', 'Network default', 'Follows the visitor’s Day/Night Shift.'],
  ['terminal', 'Green Screen', 'Phosphor on black. Always dark.'],
  ['paper', 'Fanzine', 'Photocopied cream paper.'],
  ['geocities', 'Under Construction', 'Navy sky, yellow stars, 1998.'],
  ['blueprint', 'Blueprint', 'Engineering drawing of a human.'],
  ['bubblegum', 'Bubblegum', 'Pink. Unapologetically.'],
] as const;

export const PAGE_FONTS = [
  ['site', 'Network default'],
  ['mono', 'Terminal mono'],
  ['serif', 'Library serif'],
  ['pixel', 'Pixel headings'],
  ['grotesk', 'Grotesk'],
] as const;

export const PAGE_LAYOUTS = [
  ['classic', 'Classic', 'Content left, card and badges right.'],
  ['mirrored', 'Mirrored', 'Card and badges on the left.'],
  ['single', 'Single column', 'Everything in one column, in your order.'],
] as const;

// side: which column the widget sits in for the two-column layouts.
export const PAGE_WIDGETS: Record<string, { label: string; side?: true }> = {
  specification: { label: 'Specification' },
  about: { label: 'About my meat' },
  links: { label: 'Interests & links' },
  transmissions: { label: 'Recent transmissions' },
  discussions: { label: 'Discussion activity' },
  guestbook: { label: 'Guestbook' },
  card: { label: 'Meat ID card', side: true },
  badges: { label: 'Badges', side: true },
  favourites: { label: 'Favourite humans', side: true },
};
