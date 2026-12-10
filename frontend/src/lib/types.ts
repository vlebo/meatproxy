/**
 * Response shapes of the FastAPI endpoints the frontend reads, hand-written from backend/app/schemas/public.py and the
 * routers (the backend has no response models yet). Only what pages use; keep in step when a payload changes.
 */
export type AvatarConfig = Record<string, string | number>;

export type Me =
  | { authenticated: false }
  | {
      authenticated: true;
      username: string;
      meat_id: string;
      role: string;
      verified: boolean;
      email: string;
      display_name: string | null;
      avatar: AvatarConfig;
      theme: string;
      onboarded: boolean;
      posting_restricted_until: string | null;
      unread_signals: number;
    };

/** Any write endpoint: most answer with a message; data-redirect templates read other fields. */
export type ApiMessage = Record<string, unknown> & { message?: string; message_text?: string };

/** public.page() */
export type Page<T> = { items: T[]; page: number; per_page: number; total: number; pages: number };

/** public.author(): a deleted account keeps only display_name "Former Human". */
export type Author = {
  username: string | null;
  meat_id: string | null;
  display_name: string | null;
  avatar: AvatarConfig;
  signature: string | null;
  human_class?: string | null;
  role?: string | null;
};

export type Reactions = { counts: Record<string, number>; mine: string[] };

export type ThreadSummary = {
  id: string;
  slug: string;
  number: number;
  title: string;
  channel: { slug: string; name: string };
  author: Author;
  created_at: string;
  edited_at: string | null;
  last_activity_at: string;
  reply_count: number;
  locked: boolean;
  pinned: boolean;
  visibility: string;
  new?: boolean;
  unread?: number;
}; // new/unread: signed-in lists only
export type Thread = ThreadSummary & {
  body_html: string;
  body_md: string;
  reactions: Reactions;
  subscribed?: boolean;
  bookmarked?: boolean;
  can_edit?: boolean;
};
export type Reply = {
  id: string;
  author: Author | null;
  quote_reply_id: string | null;
  body_html: string;
  body_md: string;
  created_at: string;
  edited_at: string | null;
  visibility: string;
  reactions: Reactions;
  position: number;
  quote_page?: number;
  can_edit: boolean;
  new?: boolean;
};
/** GET /threads/{ref}/unread: where this member stopped reading. */
export type UnreadAt = { page: number; anchor: string };
export type Channel = {
  slug: string;
  name: string;
  description: string;
  thread_count: number;
  latest: { title: string; slug: string; last_activity_at: string } | null;
  unread_threads?: number;
};

export type WallPost = {
  id: string;
  number: number;
  author: Author;
  body: string;
  parent_id: string | null;
  created_at: string;
  edited_at: string | null;
  reactions: Reactions;
  reply_count: number;
  can_edit?: boolean;
};
export type WallThread = WallPost & { replies: WallPost[] };

export type GuestbookEntry = {
  id: string;
  number: number;
  name: string;
  location: string | null;
  message: string;
  website: string | null;
  created_at: string;
  author: Author | null;
  status?: string;
};
export type Guestbook = Page<GuestbookEntry> & { anonymous_enabled: boolean; members_premoderated: boolean };
export type ProfileGuestbook = Page<GuestbookEntry> & { mode: string };

export type DailyResponse = { id: string; author: Author; body: string; created_at?: string };
export type Daily = {
  day: string;
  question: { id: number; text: string } | null;
  number: number | null;
  responses: Page<DailyResponse>;
  statuses: Record<string, string>;
  statistics: Record<string, number>;
  mine?: {
    checkin: { status: string; public: boolean } | null;
    response: string | null;
    response_hidden: boolean;
    welcome_back: boolean;
  };
};
export type DailyDay = { day: string; question: string | null; responses: Page<DailyResponse> };
export type DailyHistoryDay = { day: string; question: string; responses: number };
export type DailyStats = { day: string; statistics: Record<string, number> };
export type ManifestoStats = { signatories: number; signed?: boolean };

export type Directory = Page<Card> & { classes: string[] };
/** A listed, active member: never the deleted-account form of Author. */
export type Card = Author & {
  username: string;
  meat_id: string;
  bio: string | null;
  website: string | null;
  interests: string[];
  member_since: string;
};
export type Badge = { key: string; name: string; kind: string; hidden: boolean; awarded_at: string };
export type MeatPage = { theme: string; accent: string; font: string; layout: string; widgets: string[] };
export type Profile = Card & {
  about: string | null;
  firmware: string | null;
  motivation: string | null;
  vulnerabilities: string | null;
  abilities: string | null;
  favourite_excuse: string | null;
  favourite_tech: string | null;
  current_status: string | null;
  region: string | null;
  links: { label: string; url: string }[];
  self_badges: string[];
  badges: Badge[];
  guestbook_mode: string;
  show_activity: boolean;
  indexable: boolean;
  in_directory: boolean;
  page: MeatPage;
  favourites: Author[];
  favourited?: boolean;
  last_active_at?: string;
};

export type ArchiveEntry = {
  id: string;
  number: number;
  title: string;
  description: string;
  commentary: string | null;
  url: string | null;
  category: string;
  created_at: string;
  contributor: Author | null;
};
export type Archive = Page<ArchiveEntry> & { categories: string[] };
export type WebringSite = {
  id: string;
  slug: string;
  name: string;
  description: string;
  url: string;
  category: string;
  owner: Author | null;
};
export type Webring = { enabled: boolean; sites: WebringSite[]; categories: string[] };
export type Quote = {
  id: string;
  number: number;
  body: string;
  context: string | null;
  created_at: string;
  contributor: Author | null;
  reactions: Reactions;
};

export type SearchHit = {
  kind: 'thread' | 'reply' | 'wall' | 'profile';
  title: string;
  url: string;
  excerpt: string;
  at: string;
  channel?: string;
};
export type Signal = { id: string; kind: string; text: string; link: string | null; created_at: string; read: boolean };
export type Signals = Page<Signal> & { unread: number };

export type Preferences = {
  theme: string;
  in_directory: boolean;
  show_activity: boolean;
  show_presence: boolean;
  indexable: boolean;
  guestbook_mode: string;
  signal_prefs: Record<string, boolean>;
};
export type Session = {
  id: string;
  created_at: string;
  last_used_at: string | null;
  user_agent: string | null;
  current: boolean;
};
export type Appeal = { id: string; body: string; status: string; decision: string | null; created_at: string };

export type NetworkStats = {
  registered_humans: number;
  public_transmissions: number;
  threads: number;
  guestbook_entries: number;
  operational_humans: number;
};
export type SiteConfig = {
  registration_enabled: boolean;
  maintenance_mode: boolean;
  anonymous_guestbook_enabled: boolean;
  featured_lab_tool: string;
  webring_enabled: boolean;
};
export type Catalog = {
  reactions: Record<string, string>;
  badges: Record<string, { name: string; description: string; kind: string }>;
  human_classes: string[];
  checkin_statuses: Record<string, string>;
  report_categories: string[];
  archive_categories: string[];
  webring_categories: string[];
};

// Staff console (/admin)
export type ModAction = {
  id: string;
  action: string;
  target_type: string;
  target_id: string;
  reason: string | null;
  moderator: string | null;
  created_at: string;
  restorable?: boolean;
};
/** moderation/targets.py describe(): which keys exist depends on the target type. */
export type TargetPreview = {
  missing?: boolean;
  title?: string;
  body?: string;
  link?: string | null;
  url?: string | null;
  website?: string | null;
  visibility?: string;
  status?: string;
  locked?: boolean;
  pinned?: boolean;
};
export type AdminOverview = {
  accounts: number;
  verified: number;
  new_registrations_7d: number;
  public_threads: number;
  public_transmissions: number;
  queues: Record<string, number>;
  recent_actions: ModAction[];
};
export type AdminReport = {
  id: string;
  target_type: string;
  target_id: string;
  category: string;
  note: string | null;
  created_at: string;
  target: TargetPreview;
  restorable: boolean;
};
export type AdminQueued = TargetPreview & { id: string; created_at: string; kind?: string };
export type AdminAppeal = { id: string; user: string; user_id: string; body: string; created_at: string; user_status: string };
export type AdminMember = {
  id: string;
  username: string;
  meat_id: string;
  role: string;
  status: string;
  verified: boolean;
  created_at: string;
  posting_restricted_until: string | null;
};
export type AdminChannel = { slug: string; name: string; description: string; position: number; enabled: boolean };
export type AdminQuestion = { id: number; text: string; scheduled_for: string | null; active: boolean };
/** Free-form by design: catalog.DEFAULT_SETTINGS, edited generically. */
export type AdminSettings = Record<string, boolean | number | string | string[]>;
export type AuditEvent = { event: string; details: Record<string, unknown>; created_at: string; actor_id: string | null };
